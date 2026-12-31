from collections.abc import Callable
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from .agents import pin
from .definitions import Definition, catalogue
from .handoffs import event
from .plans import Revision, executable, scope
from .workspaces import Project


class Launch(Revision):
    request_key: UUID
    assignments: dict[str, UUID] = Field(default_factory=dict, max_length=24)


class Run(Project):
    run_id: UUID


where = "workspace_id=$1 AND project_id=$2 AND id=$3"
child = "workspace_id=$1 AND project_id=$2 AND run_id=$3"


async def terminal(db: Any, key: tuple[UUID, UUID, UUID], status: str) -> None:
    await event(db, key, f"run.{status}", {})
    await db.execute(
        "UPDATE runs SET status=$4,ended_at=now() WHERE " + where, *key, status
    )
    await db.execute(
        "UPDATE tasks SET status=$4 WHERE "
        + child
        + " AND status IN ('queued','running')",
        *key,
        status,
    )


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    @router.post("/start-run")
    async def start(body: Launch, user: User, db: Db) -> dict[str, UUID]:
        async with db.transaction():
            key = await scope(db, body, user["id"], True)
            existing = await db.fetchrow(
                "SELECT id,plan_revision FROM runs WHERE workspace_id=$1 AND project_id=$2 AND request_key=$3",
                *key,
                body.request_key,
            )
            if existing:
                if existing["plan_revision"] != body.revision:
                    raise HTTPException(409, "Request key already used")
                return {"run_id": existing["id"]}
            plan = await executable(db, *key, body.revision)
            if set(body.assignments) - {t.key for t in plan.tasks}:
                raise HTTPException(422, "Unknown assignment")
            run = await db.fetchval(
                "INSERT INTO runs(workspace_id,project_id,plan_revision,request_key) VALUES($1,$2,$3,$4) RETURNING id",
                *key,
                body.revision,
                body.request_key,
            )
            roles = {d.role: d for d in catalogue()}
            for t in plan.tasks:
                aid = body.assignments.get(t.key)
                d = roles[t.owner]
                if aid:
                    try:
                        d = Definition.model_validate(await pin(db, *key, run, aid))
                    except ValueError:
                        raise HTTPException(
                            409, "Agent configuration unavailable"
                        ) from None
                    if (
                        d.role != t.owner
                        or d.status != "available"
                        or d.approval == "always"
                    ):
                        raise HTTPException(
                            409,
                            "Role mismatch, paused agent or further approval required",
                        )
                await db.execute(
                    "INSERT INTO tasks(workspace_id,project_id,run_id,step_key,title,settings,agent_id) VALUES($1,$2,$3,$4,$5,$6,$7)",
                    *key,
                    run,
                    t.key,
                    t.title,
                    d.model_dump_json(),
                    aid,
                )
            await event(db, (*key, run), "run.queued", {})
            return {"run_id": run}

    @router.post("/cancel-run")
    async def cancel(body: Run, user: User, db: Db) -> dict[str, bool]:
        async with db.transaction():
            pair = await scope(db, body, user["id"], True)
            key = (*pair, body.run_id)
            if not await db.fetchval(
                "SELECT 1 FROM runs WHERE "
                + where
                + " AND plan_revision IS NOT NULL AND status IN ('queued','running') FOR UPDATE",
                *key,
            ):
                raise HTTPException(409, "Run is not active")
            await terminal(db, key, "cancelled")
            return {"cancelled": True}

    @router.post("/run-result")
    async def result(body: Run, user: User, db: Db) -> dict[str, Any]:
        pair = await scope(db, body, user["id"])
        key = (*pair, body.run_id)
        status = await db.fetchval("SELECT status FROM runs WHERE " + where, *key)
        if not status:
            raise HTTPException(404, "Unknown run")
        output = await db.fetchval(
            "SELECT body FROM artifacts WHERE " + child + " AND effect_key='final'",
            *key,
        )
        return {"status": status, "output": output}
