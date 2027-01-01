"""Minute schedules use local civil time and unique UTC dispatch keys."""

import re
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from croniter import croniter
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, StrictBool

from .compiler import compile_graph
from .executions import Start
from .plans import scope
from .workflows import Graph
from .workspaces import Project


class Schedule(Start):
    cron: str = Field(min_length=9, max_length=100)
    zone: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_+/-]+$")
    missed: Literal["skip", "once"] = "skip"


class Pause(Project):
    id: UUID
    paused: StrictBool


def upcoming(cron: str, zone: str, after: datetime, count: int = 3) -> list[datetime]:
    if len(cron.split()) != 5 or not re.fullmatch(r"[0-9*/ ,\-]+", cron):
        raise ValueError("Use five numeric cron fields.")
    tz = ZoneInfo(zone)
    iterator = croniter(
        cron, after.astimezone(tz).replace(tzinfo=None), max_years_between_matches=8
    )
    result = []
    for _ in range(1600):
        wall = iterator.get_next(datetime)
        candidate = wall.replace(tzinfo=tz, fold=0)
        instant = candidate.astimezone(UTC)
        if instant <= after or instant.astimezone(tz).replace(tzinfo=None) != wall:
            continue
        result.append(candidate)
        if len(result) == count:
            return result
    raise ValueError("No valid occurrence in the preview window.")


def preview(cron: str, zone: str) -> list[datetime]:
    try:
        return upcoming(cron, zone, datetime.now(UTC))
    except (
        ZoneInfoNotFoundError,
        ValueError,
        OverflowError,
        KeyError,
        TypeError,
    ) as exc:
        raise HTTPException(
            422, "Check your time zone and five numeric cron fields."
        ) from exc


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    @router.post("/preview-schedule")
    async def show(body: Schedule, user: User, db: Db) -> list[datetime]:
        await scope(db, body, user["id"])
        return preview(body.cron, body.zone)

    @router.post("/new-schedule")
    async def create(body: Schedule, user: User, db: Db) -> dict[str, UUID]:
        async with db.transaction():
            key = await scope(db, body, user["id"], True)
            times = preview(body.cron, body.zone)
            raw = await db.fetchval(
                "SELECT graph FROM workflow_revisions WHERE workspace_id=$1 AND project_id=$2 AND revision=$3",
                *key,
                body.revision,
            )
            if not raw:
                raise HTTPException(404, "Unknown workflow revision")
            try:
                compile_graph(Graph.model_validate_json(raw))
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            sid = await db.fetchval(
                """INSERT INTO schedules(workspace_id,project_id,owner_id,revision,cron,zone,missed,next_at)
                VALUES ($1,$2,$3,$4,$5,$6,$7,$8) RETURNING id""",
                *key,
                user["id"],
                body.revision,
                body.cron,
                body.zone,
                body.missed,
                times[0],
            )
            return {"id": sid}

    @router.post("/pause-schedule")
    async def pause(body: Pause, user: User, db: Db) -> dict[str, bool]:
        async with db.transaction():
            key = await scope(db, body, user["id"], True)
            row = await db.fetchrow(
                "SELECT * FROM schedules WHERE workspace_id=$1 AND project_id=$2 AND id=$3 FOR UPDATE",
                *key,
                body.id,
            )
            if not row:
                raise HTTPException(404, "Unknown schedule")
            if row["paused"] != body.paused:
                due = (
                    row["next_at"]
                    if body.paused
                    else preview(row["cron"], row["zone"])[0]
                )
                await db.execute(
                    "UPDATE schedules SET paused=$2,next_at=$3 WHERE id=$1",
                    body.id,
                    body.paused,
                    due,
                )
            return {"paused": body.paused}

    @router.post("/schedules")
    async def listing(body: Project, user: User, db: Db) -> list[dict[str, Any]]:
        key = await scope(db, body, user["id"])
        rows = await db.fetch(
            """SELECT id,revision,cron,zone,missed,next_at,paused,
          (SELECT json_agg(t) FROM (SELECT due,result,execution_id FROM schedule_ticks WHERE schedule_id=s.id ORDER BY due DESC LIMIT 10) t) AS history
          FROM schedules s WHERE workspace_id=$1 AND project_id=$2 ORDER BY created_at DESC""",
            *key,
        )
        import json

        return [
            {**dict(row), "history": json.loads(row["history"] or "[]")} for row in rows
        ]
