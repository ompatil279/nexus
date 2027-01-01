"""Short-lived single-file job approvals. No Docker access required by the API."""

from collections.abc import Callable
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, StrictBool

from .plans import scope
from .studio import File


class Approval(File):
    approved: StrictBool
    revision: int = Field(strict=True, ge=1)
    request_id: UUID


async def expire(db: Any) -> None:
    await db.execute("""UPDATE code_jobs SET state='unavailable'
    WHERE (state='queued' AND approved_at<now()-interval '10 seconds')
    OR (state='running' AND started_at<now()-interval '45 seconds')""")


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    @router.post("/run-code")
    async def submit(body: Approval, user: User, db: Db) -> dict[str, UUID]:
        if not body.approved or not body.path.endswith(".py"):
            raise HTTPException(422, "Approve a Python file.")
        async with db.transaction():
            key = await scope(db, body, user["id"], True)
            head = await db.fetchrow(
                "SELECT revision,source FROM code_versions WHERE workspace_id=$1 AND project_id=$2 AND path=$3 ORDER BY revision DESC LIMIT 1",
                *key,
                body.path,
            )
            if (
                not head
                or head["revision"] != body.revision
                or not head["source"].strip()
            ):
                raise HTTPException(409, "Review the latest nonempty revision.")
            await expire(db)
            if await db.fetchval(
                """SELECT count(*)>=6 OR coalesce(bool_or(state IN ('queued','running')),false)
            FROM code_jobs WHERE workspace_id=$1 AND project_id=$2 AND approved_at>now()-interval '60 seconds'""",
                *key,
            ):
                raise HTTPException(
                    429, "One active run and six approvals per minute per project."
                )
            job = await db.fetchval(
                """INSERT INTO code_jobs(workspace_id,project_id,path,revision,actor,request_id)
                VALUES ($1,$2,$3,$4,$5,$6) ON CONFLICT DO NOTHING RETURNING id""",
                *key,
                body.path,
                body.revision,
                user["id"],
                body.request_id,
            )
            if not job:
                raise HTTPException(409, "Duplicate approval.")
            return {"id": job}

    @router.post("/code-results")
    async def results(body: File, user: User, db: Db) -> list[dict[str, Any]]:
        key = await scope(db, body, user["id"])
        await expire(db)
        rows = await db.fetch(
            """SELECT id,revision,approved_at,state,output,truncated,exit_code FROM code_jobs
            WHERE workspace_id=$1 AND project_id=$2 AND path=$3 AND actor=$4 ORDER BY approved_at DESC LIMIT 5""",
            *key,
            body.path,
            user["id"],
        )
        return [dict(r) for r in rows]
