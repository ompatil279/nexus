"""Internal messages reference a task's pinned role and checkpoint or artifact."""

from typing import Any, Self
from uuid import UUID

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
