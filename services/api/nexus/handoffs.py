"""Internal messages reference a task's pinned role and checkpoint or artifact."""

import json
from typing import Any, Self
from uuid import UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field, model_validator

Scope = tuple[UUID, UUID, UUID]
where = "workspace_id=$1 AND project_id=$2 AND run_id=$3"


class Handoff(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    workspace_id: UUID
    project_id: UUID
    run_id: UUID
    sequence: int = Field(strict=True, gt=0, le=9223372036854775807)
    correlation_id: UUID
    sender: UUID
    recipient: UUID
    artifact_id: UUID | None = None

    @model_validator(mode="after")
    def distinct(self) -> Self:
        if self.sender == self.recipient:
            raise ValueError("A task cannot hand off to itself")
        return self


async def enqueue(db: Any, key: Scope, msg: Handoff) -> bool:
    if (msg.workspace_id, msg.project_id, msg.run_id) != key:
        raise ValueError("Delivery scope mismatch")
    async with db.transaction():
        inserted = await db.fetchval(
            """INSERT INTO handoffs(workspace_id,project_id,run_id,sequence,correlation_id,sender,recipient,artifact_id)
        VALUES($1,$2,$3,$4,$5,$6,$7,$8) ON CONFLICT DO NOTHING RETURNING sequence""",
            *key,
            msg.sequence,
            msg.correlation_id,
            msg.sender,
            msg.recipient,
            msg.artifact_id,
        )
        if not inserted:
            row = await db.fetchrow(
                "SELECT sequence,correlation_id,sender,recipient,artifact_id FROM handoffs WHERE "
                + where
                + " AND sequence=$4",
                *key,
                msg.sequence,
            )
            if not row or any(getattr(msg, k) != v for k, v in row.items()):
                raise ValueError("Conflicting handoff replay")
            return False
        await db.execute(
            "INSERT INTO team_outbox(workspace_id,project_id,run_id,sequence) VALUES($1,$2,$3,$4)",
            *key,
            msg.sequence,
        )
        return True


async def event(db: Any, key: Scope, kind: str, payload: dict[str, object]) -> None:
    """Caller owns the transaction and run row lock."""
    await db.execute(
        """INSERT INTO run_events(workspace_id,project_id,run_id,sequence,kind,payload)
    SELECT $1,$2,$3,coalesce(max(sequence),0)+1,$4,$5 FROM run_events WHERE """
        + where,
        *key,
        kind,
        json.dumps(payload),
    )


async def deliver(db: Any, key: Scope) -> int:
    """Atomically publish the contiguous pending prefix to the run event log."""
    async with db.transaction():
        if not await db.fetchval(
            "SELECT 1 FROM runs WHERE workspace_id=$1 AND project_id=$2 AND id=$3 FOR UPDATE",
            *key,
        ):
            raise ValueError("Run unavailable")
        cursor = await db.fetchval(
            "SELECT coalesce(max(sequence),0) FROM team_outbox WHERE "
            + where
            + " AND delivered_at IS NOT NULL",
            *key,
        )
        pending = await db.fetch(
            """SELECT sequence,sender,recipient,correlation_id,artifact_id FROM team_outbox
         JOIN handoffs USING(workspace_id,project_id,run_id,sequence) WHERE """
            + where
            + " AND delivered_at IS NULL ORDER BY sequence",
            *key,
        )
        n = 0
        for row in pending:
            if row["sequence"] != cursor + n + 1:
                break
            data = {k: str(v) if isinstance(v, UUID) else v for k, v in row.items()}
            await event(db, key, "agent.handoff", data)
            await db.execute(
                "UPDATE team_outbox SET delivered_at=now() WHERE "
                + where
                + " AND sequence=$4",
                *key,
                row["sequence"],
            )
            n += 1
        return n


async def dispatch(db: Any, key: Scope, sender: UUID, recipients: list[UUID]) -> None:
    """Append once per graph edge under the checkpoint transaction's run lock."""
    seq = await db.fetchval(
        "SELECT coalesce(max(sequence),0) FROM handoffs WHERE " + where, *key
    )
    for recipient in recipients:
        cid = uuid5(key[2], f"{sender}/{recipient}")
        if await db.fetchval(
            "SELECT 1 FROM handoffs WHERE " + where + " AND correlation_id=$4",
            *key,
            cid,
        ):
            continue
        seq += 1
        await enqueue(
            db,
            key,
            Handoff(
                workspace_id=key[0],
                project_id=key[1],
                run_id=key[2],
                sender=sender,
                recipient=recipient,
                sequence=seq,
                correlation_id=cid,
            ),
        )
