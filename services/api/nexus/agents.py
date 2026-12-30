import json
from collections.abc import Callable
from typing import Annotated, Any
from uuid import UUID

import asyncpg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from .definitions import ROLES, Definition, catalogue
from .gateway import Models
from .preview import Preview, sandbox
from .workspaces import Workspace, access


class Publish(Workspace):
    agent_id: UUID | None = None
    expected_revision: int = Field(ge=0, strict=True)
    definition: Definition


class Agent(Workspace):
    agent_id: UUID


async def editor(db: Any, wid: UUID, uid: UUID) -> None:
    if (await access(db, wid, uid))["role"] not in ("owner", "admin"):
        raise HTTPException(403, "Only workspace administrators can edit agents")


async def pin(db: Any, wid: UUID, pid: UUID, run: UUID, aid: UUID) -> dict[str, Any]:
    """Call inside the transaction that creates a run. Replays reuse the first revision."""
    await db.execute(
        """INSERT INTO run_agents
        SELECT workspace_id,$2,$3,agent_id,revision FROM agent_revisions
        WHERE workspace_id=$1 AND agent_id=$4 ORDER BY revision DESC LIMIT 1
        ON CONFLICT DO NOTHING""",
        wid,
        pid,
        run,
        aid,
    )
    value = await db.fetchval(
        """SELECT definition FROM run_agents JOIN agent_revisions
        USING(workspace_id,agent_id,revision)
        WHERE workspace_id=$1 AND project_id=$2 AND run_id=$3 AND agent_id=$4""",
        wid,
        pid,
        run,
        aid,
    )
    if not value:
        raise HTTPException(404, "No published agent")
    return dict(json.loads(value))


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    @router.post("/preview")
    async def preview(body: Preview, user: User, db: Db) -> dict[str, str]:
        await editor(db, body.workspace_id, user["id"])
        return await sandbox(body)

    @router.post("/draft")
    async def draft(body: Publish, user: User, db: Db) -> dict[str, bool]:
        await editor(db, body.workspace_id, user["id"])
        if body.agent_id and not await db.fetchval(
            "SELECT 1 FROM agents WHERE workspace_id=$1 AND id=$2",
            body.workspace_id,
            body.agent_id,
        ):
            raise HTTPException(404, "Agent unavailable")
        await db.execute(
            """INSERT INTO studio_drafts(workspace_id,user_id,content) VALUES($1,$2,$3)
         ON CONFLICT(workspace_id,user_id) DO UPDATE SET content=excluded.content,saved_at=now()""",
            body.workspace_id,
            user["id"],
            body.model_dump_json(),
        )
        return {"saved": True}

    @router.post("/agents")
    async def listing(body: Workspace, user: User, db: Db) -> dict[str, Any]:
        member = await access(db, body.workspace_id, user["id"])
        rows = await db.fetch(
            """SELECT DISTINCT ON (agent_id) agent_id,revision,definition
            FROM agent_revisions WHERE workspace_id=$1 ORDER BY agent_id,revision DESC""",
            body.workspace_id,
        )
        draft_json = await db.fetchval(
            "SELECT content FROM studio_drafts WHERE workspace_id=$1 AND user_id=$2",
            body.workspace_id,
            user["id"],
        )
        return {
            "draft": json.loads(draft_json)
            if draft_json and member["role"] != "member"
            else None,
            "editable": member["role"] in ("owner", "admin"),
            "models": Models().local_models(),
            "templates": catalogue(),
            "roles": ROLES,
            "agents": [
                {**dict(r), "definition": json.loads(r["definition"])} for r in rows
            ],
        }

    @router.post("/revisions")
    async def revisions(body: Agent, user: User, db: Db) -> list[dict[str, Any]]:
        await access(db, body.workspace_id, user["id"])
        rows = await db.fetch(
            """SELECT revision,definition,published_at FROM agent_revisions
        WHERE workspace_id=$1 AND agent_id=$2 ORDER BY revision DESC""",
            body.workspace_id,
            body.agent_id,
        )
        return [{**dict(r), "definition": json.loads(r["definition"])} for r in rows]

    @router.post("/publish")
    async def publish(body: Publish, user: User, db: Db) -> dict[str, Any]:
        wid, aid, d = body.workspace_id, body.agent_id, body.definition
        await editor(db, wid, user["id"])
        try:
            async with db.transaction():
                if aid is None:
                    aid = await db.fetchval(
                        "INSERT INTO agents(workspace_id,name,role) VALUES($1,$2,$3) RETURNING id",
                        wid,
                        d.name,
                        d.role,
                    )
                elif not await db.fetchval(
                    "SELECT 1 FROM agents WHERE workspace_id=$1 AND id=$2 FOR UPDATE",
                    wid,
                    aid,
                ):
                    raise HTTPException(404, "Agent unavailable")
                current = await db.fetchval(
                    "SELECT coalesce(max(revision),0) FROM agent_revisions WHERE workspace_id=$1 AND agent_id=$2",
                    wid,
                    aid,
                )
                if current != body.expected_revision:
                    raise HTTPException(409, "Revision changed. Reload before editing.")
                await db.execute(
                    "UPDATE agents SET name=$3,role=$4 WHERE workspace_id=$1 AND id=$2",
                    wid,
                    aid,
                    d.name,
                    d.role,
                )
                await db.execute(
                    "INSERT INTO agent_revisions(workspace_id,agent_id,revision,definition,published_by) VALUES($1,$2,$3,$4,$5)",
                    wid,
                    aid,
                    current + 1,
                    d.model_dump_json(),
                    user["id"],
                )
                return {"agent_id": aid, "revision": current + 1}
        except asyncpg.UniqueViolationError:
            raise HTTPException(409, "Agent name already taken") from None
