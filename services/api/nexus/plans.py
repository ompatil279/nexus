import json
from collections import Counter
from collections.abc import Callable
from graphlib import CycleError, TopologicalSorter
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from .definitions import ROLES
from .planning import Goal, Plan, outline, propose
from .workspaces import Project, access


class Generate(Project):
    goal: Goal
    method: Literal["rules", "ollama"]


class Revision(Project):
    revision: int = Field(strict=True, ge=0)


class Save(Revision):
    plan: Plan


def validate_graph(plan: Plan) -> None:
    graph = {t.key: t.needs for t in plan.tasks}
    if len(graph) != len(plan.tasks):
        raise ValueError("Task IDs must be unique")
    fan: Counter[str] = Counter()
    for key, needs in graph.items():
        if len(set(needs)) != len(needs):
            raise ValueError(f"{key} has duplicate dependencies")
        if set(needs) - graph.keys():
            raise ValueError(f"{key} references a missing task")
        fan.update(needs)
    if max(fan.values(), default=0) > 4:
        raise ValueError("A task can feed at most four direct dependents")
    try:
        TopologicalSorter(graph).prepare()
    except CycleError as e:
        raise ValueError("Dependency cycle: " + " → ".join(e.args[1])) from None
    if sum(t.cap for t in plan.tasks) > plan.budget:
        raise ValueError("Task caps exceed the plan budget")


async def scope(
    db: Any, body: Project, uid: UUID, write: bool = False
) -> tuple[UUID, UUID]:
    member = await access(db, body.workspace_id, uid)
    if write and member["role"] == "member":
        raise HTTPException(403, "An administrator must edit or accept this plan")
    key = body.workspace_id, body.project_id
    if not await db.fetchval(
        "SELECT 1 FROM projects WHERE workspace_id=$1 AND id=$2"
        + (" FOR UPDATE" if write else ""),
        *key,
    ):
        raise HTTPException(404, "Unknown project")
    return key


latest = "SELECT revision,plan,accepted_at FROM project_plans WHERE workspace_id=$1 AND project_id=$2 ORDER BY revision DESC LIMIT 1"


async def executable(db: Any, wid: UUID, pid: UUID, revision: int) -> Plan:
    row = await db.fetchrow(latest, wid, pid)
    if not row or row["revision"] != revision or not row["accepted_at"]:
        raise HTTPException(409, "Accept the latest saved revision before running")
    p = Plan.model_validate_json(row["plan"])
    validate_graph(p)
    return p


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    @router.post("/plan")
    async def read(body: Project, user: User, db: Db) -> dict[str, Any]:
        key = await scope(db, body, user["id"])
        row = await db.fetchrow(latest, *key)
        return {
            "roles": list(ROLES),
            "revision": row["revision"] if row else 0,
            "plan": json.loads(row["plan"]) if row else None,
            "accepted": bool(row and row["accepted_at"]),
        }

    @router.post("/generate-plan")
    async def generate(body: Generate, user: User, db: Db) -> Plan:
        await scope(db, body, user["id"], True)
        if body.method == "rules":
            return outline(body.goal)
        try:
            return await propose(body.goal)
        except ValueError:
            raise HTTPException(
                422, "Ollama did not return a usable plan. Try rules or retry."
            ) from None

    async def current(db: Any, body: Revision, uid: UUID) -> tuple[UUID, UUID]:
        key = await scope(db, body, uid, True)
        revision = await db.fetchval(latest, *key)
        if (revision or 0) != body.revision:
            raise HTTPException(409, "Plan changed. Reload before editing.")
        return key

    @router.post("/save-plan")
    async def save(body: Save, user: User, db: Db) -> dict[str, int]:
        try:
            validate_graph(body.plan)
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
        async with db.transaction():
            key = await current(db, body, user["id"])
            await db.execute(
                "INSERT INTO project_plans(workspace_id,project_id,revision,plan,author) VALUES($1,$2,$3,$4,$5)",
                *key,
                body.revision + 1,
                body.plan.model_dump_json(),
                user["id"],
            )
            return {"revision": body.revision + 1}

    @router.post("/accept-plan")
    async def accept(body: Revision, user: User, db: Db) -> dict[str, bool]:
        async with db.transaction():
            key = await current(db, body, user["id"])
            if not body.revision:
                raise HTTPException(409, "Save a plan first")
            await db.execute(
                "UPDATE project_plans SET accepted_at=now(),accepted_by=$4 WHERE workspace_id=$1 AND project_id=$2 AND revision=$3 AND accepted_at IS NULL",
                *key,
                body.revision,
                user["id"],
            )
            return {"accepted": True}
