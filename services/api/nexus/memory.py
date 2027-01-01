"""Explicit, revision-bound recall. Never push private notes into vector indexes."""

from collections.abc import Callable
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field, StrictBool, StringConstraints

from .plans import scope
from .workspaces import Project, access

Kind = Literal[
    "session",
    "project",
    "preference",
    "agent",
    "episodic",
    "semantic",
    "procedural",
    "organization",
]
Note = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)
]


class Remember(Project):
    kind: Kind
    content: Note
    consent: StrictBool
    days: int = Field(strict=True, ge=1, le=365)
    source_id: UUID | None = None
    agent_id: UUID | None = None


class Revision(Project):
    id: UUID
    revision: int = Field(strict=True, ge=1)


class Edit(Revision):
    content: Note
    consent: StrictBool


async def visible(
    db: Any, body: Project, uid: UUID, request: Request
) -> list[dict[str, Any]]:
    key = await scope(db, body, uid)
    rows = await db.fetch(
        """SELECT m.id,m.owner_id=$3 AS mine,m.kind,m.content,m.revision,m.expires_at,
       m.source_id,s.name AS source_name,m.agent_id,a.name AS agent_name
       FROM memories m LEFT JOIN sources s ON (m.workspace_id,m.project_id,m.source_id)=(s.workspace_id,s.project_id,s.id)
       LEFT JOIN agents a ON (m.workspace_id,m.agent_id)=(a.workspace_id,a.id)
       WHERE m.workspace_id=$1 AND (m.project_id=$2 OR m.kind IN ('preference','organization'))
       AND (m.owner_id=$3 OR m.kind='organization') AND m.expires_at>now()
       AND (m.session_digest IS NULL OR m.session_digest=$4)
       AND (m.source_id IS NULL OR s.state='ready')
       ORDER BY m.consent_at DESC""",
        *key,
        uid,
        request.state.session_digest,
    )
    return [dict(row) for row in rows]


async def recall(
    db: Any, body: Project, uid: UUID, request: Request, chosen: dict[UUID, int]
) -> str:
    if not chosen:
        return ""
    rows = await visible(db, body, uid, request)
    active = [r for r in rows if chosen.get(r["id"]) == r["revision"]]
    if len(active) != len(chosen):
        raise HTTPException(409, "Refresh saved memories before sending")
    return "\n".join(f"{r['kind']}: {r['content']}" for r in active)


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    @router.post("/memories")
    async def listing(
        body: Project, user: User, db: Db, request: Request
    ) -> dict[str, Any]:
        rows = await visible(db, body, user["id"], request)
        agents = await db.fetch(
            "SELECT id,name FROM agents WHERE workspace_id=$1 ORDER BY name",
            body.workspace_id,
        )
        return {"items": rows, "agents": [dict(a) for a in agents]}

    @router.post("/remember")
    async def save(
        body: Remember, user: User, db: Db, request: Request
    ) -> dict[str, UUID]:
        if not body.consent:
            raise HTTPException(422, "Consent required")
        if (body.kind == "agent") != (body.agent_id is not None) or (
            body.source_id and body.kind in ("preference", "organization")
        ):
            raise HTTPException(422, "Invalid memory scope")
        async with db.transaction():
            key = await scope(db, body, user["id"], body.kind == "organization")
            if body.agent_id and not await db.fetchval(
                "SELECT 1 FROM agents WHERE workspace_id=$1 AND id=$2",
                body.workspace_id,
                body.agent_id,
            ):
                raise HTTPException(404, "Agent unavailable")
            if body.source_id and not await db.fetchval(
                "SELECT 1 FROM sources WHERE workspace_id=$1 AND project_id=$2 AND id=$3 AND state='ready' FOR SHARE",
                *key,
                body.source_id,
            ):
                raise HTTPException(404, "Source unavailable")
            sid = request.state.session_digest if body.kind == "session" else None
            mid = await db.fetchval(
                """INSERT INTO memories(workspace_id,project_id,owner_id,kind,content,source_id,agent_id,session_digest,expires_at)
                VALUES($1,$2,$3,$4,$5,$6,$7,$8,least(now()+make_interval(days=>$9),(SELECT expires_at FROM sessions WHERE digest=$8))) RETURNING id""",
                *key,
                user["id"],
                body.kind,
                body.content,
                body.source_id,
                body.agent_id,
                sid,
                body.days,
            )
            return {"id": mid}

    async def authorize(
        body: Revision, user: dict[str, Any], db: Any, request: Request
    ) -> None:
        row = next(
            (
                r
                for r in await visible(db, body, user["id"], request)
                if r["id"] == body.id
            ),
            None,
        )
        if not row:
            raise HTTPException(404, "Memory unavailable")
        if (
            not row["mine"]
            and (await access(db, body.workspace_id, user["id"]))["role"] == "member"
        ):
            raise HTTPException(
                403, "Only the author or an administrator may remove shared notes"
            )
        if (
            isinstance(body, Edit)
            and row["kind"] == "organization"
            and (await access(db, body.workspace_id, user["id"]))["role"] == "member"
        ):
            raise HTTPException(403, "Administrator required")

    @router.post("/correct-memory")
    async def correct(
        body: Edit, user: User, db: Db, request: Request
    ) -> dict[str, int]:
        if not body.consent:
            raise HTTPException(422, "Consent required")
        await authorize(body, user, db, request)
        revision = await db.fetchval(
            "UPDATE memories SET content=$3,revision=revision+1,consent_at=now() WHERE id=$1 AND revision=$2 AND expires_at>now() RETURNING revision",
            body.id,
            body.revision,
            body.content,
        )
        if not revision:
            raise HTTPException(409, "Memory changed. Refresh before editing")
        return {"revision": revision}

    @router.post("/forget")
    async def forget(
        body: Revision, user: User, db: Db, request: Request
    ) -> dict[str, bool]:
        await authorize(body, user, db, request)
        if not await db.fetchval(
            "DELETE FROM memories WHERE id=$1 AND revision=$2 RETURNING id",
            body.id,
            body.revision,
        ):
            raise HTTPException(409, "Memory changed. Refresh before deletion")
        return {"forgotten": True}
