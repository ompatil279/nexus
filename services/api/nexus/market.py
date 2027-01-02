"""Private declarative packages built from the local catalogue."""

import json
from collections.abc import Callable
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ConfigDict, Field, StrictBool

from .agents import editor
from .definitions import ROLES, Definition
from .gateway import Models
from .workspaces import Workspace, access


class Key(Workspace):
    model_config = ConfigDict(extra="forbid")
    role: str = Field(max_length=80)
    version: int = Field(ge=1, strict=True)


class Release(Key):
    tools: list[str] = Field(max_length=8)
    memory: Literal["none", "project"] = "none"
    output: Literal["markdown", "json", "pdf"] = "markdown"


class Rating(Key):
    stars: int = Field(ge=1, le=5, strict=True)


class Install(Key):
    approved: StrictBool
    expected_revision: int = Field(strict=True, ge=0)
    permissions: list[str] = Field(max_length=9)


def permissions(d: Definition) -> list[str]:
    return sorted([*d.tools, *(["memory.project"] if d.memory == "project" else [])])


def definition(body: Release) -> Definition:
    template = ROLES.get(body.role)
    if (
        not template
        or not set(body.tools) <= set(template.tools)
        or len(set(body.tools)) != len(body.tools)
    ):
        raise HTTPException(422, "Select a template and its allowed tools.")
    return Definition(
        name="Package · " + body.role,
        role=body.role,
        model=Models().ollama_model,
        tools=sorted(body.tools),
        memory=body.memory,
        output=body.output,
        instructions=template.instructions,
        approval="always",
    )


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    @router.post("/market")
    async def market(body: Workspace, user: User, db: Db) -> dict[str, Any]:
        wid = body.workspace_id
        member = await access(db, wid, user["id"])
        rows = await db.fetch(
            """SELECT p.role,p.version,p.manifest,p.created_at,
            round(avg(r.stars),1)::float rating,count(r.stars) votes FROM packages p
            LEFT JOIN package_ratings r USING(workspace_id,role,version)
            WHERE p.workspace_id=$1 GROUP BY p.workspace_id,p.role,p.version ORDER BY p.role,p.version DESC""",
            wid,
        )
        installed = await db.fetch(
            "SELECT role,version,revision,agent_id FROM package_installs WHERE workspace_id=$1 ORDER BY revision DESC",
            wid,
        )
        return {
            "editable": member["role"] != "member",
            "roles": ROLES,
            "packages": [
                {**dict(r), "manifest": json.loads(r["manifest"])} for r in rows
            ],
            "installs": [dict(r) for r in installed],
        }

    @router.post("/package-release")
    async def release(body: Release, user: User, db: Db) -> dict[str, int]:
        wid = body.workspace_id
        await editor(db, wid, user["id"])
        d = definition(body)
        manifest = {
            "role": d.role,
            "tools": d.tools,
            "output": d.output,
            "memory": d.memory,
            "instructions": d.instructions,
            "approval": d.approval,
            "permissions": permissions(d),
        }
        async with db.transaction():
            await db.execute("SELECT id FROM workspaces WHERE id=$1 FOR UPDATE", wid)
            latest = await db.fetchrow(
                "SELECT version,manifest FROM packages WHERE workspace_id=$1 AND role=$2 ORDER BY version DESC LIMIT 1",
                wid,
                body.role,
            )
            if body.version != (latest["version"] + 1 if latest else 1) or (
                latest and json.loads(latest["manifest"]) == manifest
            ):
                raise HTTPException(
                    409, "Version changed or identical. Review the latest package."
                )
            await db.execute(
                "INSERT INTO packages(workspace_id,role,version,manifest,author) VALUES ($1,$2,$3,$4,$5)",
                wid,
                body.role,
                body.version,
                json.dumps(manifest),
                user["id"],
            )
        return {"version": body.version}

    @router.post("/package-rate")
    async def rate(body: Rating, user: User, db: Db) -> dict[str, bool]:
        await access(db, body.workspace_id, user["id"])
        if not await db.fetchval(
            "SELECT 1 FROM package_installs WHERE workspace_id=$1 AND role=$2 AND version=$3",
            body.workspace_id,
            body.role,
            body.version,
        ):
            raise HTTPException(409, "Only installed versions may be rated.")
        await db.execute(
            """INSERT INTO package_ratings VALUES($1,$2,$3,$4,$5)
            ON CONFLICT(workspace_id,role,version,reviewer) DO UPDATE SET stars=$5""",
            body.workspace_id,
            body.role,
            body.version,
            user["id"],
            body.stars,
        )
        return {"saved": True}
