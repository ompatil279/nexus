"""Virtual project files. Only reviewed versions are visible to other members."""

import re
from collections.abc import Callable
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, field_validator

from .plans import scope
from .workspaces import Project


class File(Project):
    path: str = Field(max_length=160)

    @field_validator("path")
    @classmethod
    def portable(cls, value: str) -> str:
        parts = value.split("/")
        if len(parts) > 8 or any(
            not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,62}", p)
            or p.endswith(".")
            or re.fullmatch(r"(?i:con|prn|aux|nul|com[0-9]|lpt[0-9])", p.split(".")[0])
            for p in parts
        ):
            raise ValueError("Use portable relative paths.")
        return value


class Change(File):
    revision: int = Field(strict=True, ge=1)
    token: UUID | None
    source: str = Field(max_length=32000, pattern=r"^[^\x00]*$")
    action: Literal["draft", "approve", "reject"]


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    @router.post("/code-tree")
    async def tree(body: Project, user: User, db: Db) -> list[dict[str, Any]]:
        key = await scope(db, body, user["id"])
        rows = await db.fetch(
            """SELECT DISTINCT ON (v.path) v.path,v.revision,v.source,d.source draft,d.token,d.revision base
            FROM code_versions v LEFT JOIN code_drafts d ON
            (v.workspace_id,v.project_id,v.path)=(d.workspace_id,d.project_id,d.path) AND d.author=$3
            WHERE v.workspace_id=$1 AND v.project_id=$2 ORDER BY v.path,v.revision DESC""",
            *key,
            user["id"],
        )
        return [dict(r) for r in rows]

    @router.post("/code-create")
    async def create(body: File, user: User, db: Db) -> dict[str, int]:
        async with db.transaction():
            key = await scope(db, body, user["id"], True)
            paths = await db.fetch(
                "SELECT path FROM code_versions WHERE workspace_id=$1 AND project_id=$2 AND revision=1",
                *key,
            )
            target = body.path.lower() + "/"
            if len(paths) >= 48 or any(
                (p["path"].lower() + "/").startswith(target)
                or target.startswith(p["path"].lower() + "/")
                for p in paths
            ):
                raise HTTPException(
                    409,
                    "File already exists, conflicts with a directory or exceeds 48 files.",
                )
            await db.execute(
                "INSERT INTO code_versions(workspace_id,project_id,path,revision,source,author) VALUES ($1,$2,$3,1,'',$4)",
                *key,
                body.path,
                user["id"],
            )
        return {"revision": 1}

    @router.post("/code-history")
    async def history(body: File, user: User, db: Db) -> list[dict[str, Any]]:
        key = await scope(db, body, user["id"])
        rows = await db.fetch(
            "SELECT revision,source,saved_at FROM code_versions WHERE workspace_id=$1 AND project_id=$2 AND path=$3 ORDER BY revision DESC LIMIT 30",
            *key,
            body.path,
        )
        return [dict(r) for r in rows]

    @router.post("/code-change")
    async def update(body: Change, user: User, db: Db) -> dict[str, Any]:
        async with db.transaction():
            key = await scope(db, body, user["id"], True)
            args = (*key, body.path, user["id"])
            head = await db.fetchrow(
                "SELECT revision,source FROM code_versions WHERE workspace_id=$1 AND project_id=$2 AND path=$3 ORDER BY revision DESC LIMIT 1",
                *args[:3],
            )
            if not head:
                raise HTTPException(404, "Unknown file")
            draft = await db.fetchrow(
                "SELECT * FROM code_drafts WHERE workspace_id=$1 AND project_id=$2 AND path=$3 AND author=$4",
                *args,
            )
            if (draft["token"] if draft else None) != body.token or (
                draft and draft["revision"] != body.revision
            ):
                raise HTTPException(
                    409, "Draft changed in another tab. Copy your edits and reload."
                )
            if body.action != "reject" and head["revision"] != body.revision:
                raise HTTPException(
                    409, "Revision changed. Copy your edits and reload."
                )
            if body.action == "draft":
                token = await db.fetchval(
                    """INSERT INTO code_drafts(workspace_id,project_id,path,author,revision,source)
                    VALUES ($1,$2,$3,$4,$5,$6) ON CONFLICT (workspace_id,project_id,path,author)
                    DO UPDATE SET token=gen_random_uuid(),source=excluded.source RETURNING token""",
                    *args,
                    body.revision,
                    body.source,
                )
                return {"token": token}
            if not draft or body.source != draft["source"]:
                raise HTTPException(409, "Review the saved draft first.")
            if body.action == "approve":
                if head["source"] == body.source:
                    raise HTTPException(422, "No changes.")
                await db.execute(
                    "INSERT INTO code_versions(workspace_id,project_id,path,author,revision,source) VALUES ($1,$2,$3,$4,$5,$6)",
                    *args,
                    body.revision + 1,
                    body.source,
                )
            await db.execute(
                "DELETE FROM code_drafts WHERE workspace_id=$1 AND project_id=$2 AND path=$3 AND author=$4",
                *args,
            )
            return {"revision": head["revision"] + int(body.action == "approve")}
