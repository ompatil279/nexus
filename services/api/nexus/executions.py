import json
from collections.abc import Callable
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, StrictBool

from .compiler import compile_graph
from .gateway import Models
from .plans import scope
from .workflows import Graph, Key
from .workspaces import Project


class Start(Project):
    revision: int = Field(strict=True, ge=1, le=2147483647)


class Vote(Project):
    execution_id: UUID
    node: Key
    approved: StrictBool


async def enqueue(db: Any, body: Start, uid: UUID) -> UUID:
    async with db.transaction():
        key = await scope(db, body, uid, True)
        raw = await db.fetchval(
            "SELECT graph FROM workflow_revisions WHERE workspace_id=$1 AND project_id=$2 AND revision=$3",
            *key,
            body.revision,
        )
        if not raw:
            raise HTTPException(404, "Workflow revision unavailable")
        try:
            compile_graph(Graph.model_validate_json(raw))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        rid = await db.fetchval(
            """INSERT INTO executions(workspace_id,project_id,revision,owner_id,model)
             VALUES ($1,$2,$3,$4,$5) ON CONFLICT DO NOTHING RETURNING id""",
            *key,
            body.revision,
            uid,
            Models().ollama_model,
        )
        if not rid:
            raise HTTPException(409, "A run is already active.")
        return UUID(str(rid))


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    @router.post("/execute-workflow")
    async def start(body: Start, user: User, db: Db) -> dict[str, UUID]:
        return {"id": await enqueue(db, body, user["id"])}

    @router.post("/executions")
    async def history(body: Project, user: User, db: Db) -> list[dict[str, Any]]:
        key = await scope(db, body, user["id"])
        rows = await db.fetch(
            """SELECT id,revision,status,pending,preview,outputs,created_at,
        (SELECT array_agg(node) FROM execution_files WHERE execution_id=e.id) AS files,
        EXISTS(SELECT 1 FROM execution_votes WHERE execution_id=e.id AND node=e.pending) AS decided
        FROM executions e WHERE workspace_id=$1 AND project_id=$2 ORDER BY created_at DESC LIMIT 10""",
            *key,
        )
        return [{**dict(r), "outputs": json.loads(r["outputs"])} for r in rows]

    @router.post("/vote")
    async def vote(body: Vote, user: User, db: Db) -> dict[str, bool]:
        async with db.transaction():
            key = await scope(db, body, user["id"], True)
            found = await db.fetchval(
                """SELECT id FROM executions WHERE workspace_id=$1 AND project_id=$2 AND id=$3
                 AND status='waiting' AND pending=$4 FOR UPDATE""",
                *key,
                body.execution_id,
                body.node,
            )
            if not found or not await db.fetchval(
                "INSERT INTO execution_votes VALUES($1,$2,$3,$4,now()) ON CONFLICT DO NOTHING RETURNING true",
                body.execution_id,
                body.node,
                body.approved,
                user["id"],
            ):
                raise HTTPException(409, "Decision unavailable or already recorded")
        return {"recorded": True}
