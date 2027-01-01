import asyncio
import json
from collections.abc import Callable
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from .exports import issue
from .finance import Assumptions, forecast, workbook
from .plans import scope
from .workspaces import Project


class Create(Project):
    assumptions: Assumptions


class Export(Project):
    scenario_id: UUID


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    @router.post("/scenarios")
    async def listing(body: Project, user: User, db: Db) -> list[dict[str, Any]]:
        key = await scope(db, body, user["id"])
        rows = await db.fetch(
            "SELECT id,assumptions,created_at FROM scenarios WHERE workspace_id=$1 AND project_id=$2 ORDER BY created_at DESC LIMIT 100",
            *key,
        )
        return [
            {
                **dict(row),
                "assumptions": json.loads(row["assumptions"]),
                "projection": forecast(
                    Assumptions.model_validate_json(row["assumptions"])
                ),
            }
            for row in rows
        ]

    @router.post("/scenario")
    async def create(body: Create, user: User, db: Db) -> dict[str, UUID]:
        key = await scope(db, body, user["id"], True)
        sid = await db.fetchval(
            "INSERT INTO scenarios(workspace_id,project_id,author,assumptions) VALUES($1,$2,$3,$4) RETURNING id",
            *key,
            user["id"],
            body.assumptions.model_dump_json(),
        )
        return {"id": sid}

    @router.post("/export-scenario")
    async def export(body: Export, user: User, db: Db) -> dict[str, Any]:
        key = await scope(db, body, user["id"])
        raw = await db.fetchval(
            "SELECT assumptions FROM scenarios WHERE workspace_id=$1 AND project_id=$2 AND id=$3",
            *key,
            body.scenario_id,
        )
        if not raw:
            raise HTTPException(404, "Scenario unavailable")
        data = await asyncio.to_thread(workbook, Assumptions.model_validate_json(raw))
        return await issue(
            db,
            key,
            user["id"],
            "projection.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            data,
        )
