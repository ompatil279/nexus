"""Immutable outlines pin a scenario and a specifically approved evidence excerpt."""

import json
from collections.abc import Callable
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StrictBool, StringConstraints

from .plans import scope
from .workspaces import Project

Heading = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=44, pattern=r"^[^\x00-\x1f]+$"
    ),
]


class Outline(BaseModel):
    brand: Annotated[Heading, Field(max_length=26)]
    accent: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    titles: list[Heading] = Field(min_length=4, max_length=4)
    notes: list[
        Annotated[
            str, StringConstraints(min_length=1, max_length=1500, pattern=r"^[^\x00]+$")
        ]
    ] = Field(min_length=4, max_length=4)


class Draft(Project):
    notebook_id: UUID
    article: int = Field(strict=True, ge=0, le=5)
    scenario_id: UUID
    approved: StrictBool
    outline: Outline


class Deck(Project):
    deck_id: UUID


async def evidence(
    db: Any, key: tuple[UUID, UUID], notebook: UUID, index: int, scenario: UUID
) -> tuple[dict[str, Any], dict[str, Any]]:
    row = await db.fetchrow(
        """SELECT articles,sample,assumptions FROM notebooks n JOIN scenarios s USING(workspace_id,project_id)
        WHERE n.workspace_id=$1 AND n.project_id=$2 AND n.id=$3 AND s.id=$4""",
        *key,
        notebook,
        scenario,
    )
    if row:
        pages = json.loads(row["articles"])
        if index < len(pages) and pages[index]["state"] == "excerpt":
            return {**pages[index], "sample": row["sample"]}, json.loads(
                row["assumptions"]
            )
    raise HTTPException(422, "Select project evidence and a saved scenario.")


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    @router.post("/save-deck")
    async def save(body: Draft, user: User, db: Db) -> dict[str, UUID]:
        if not body.approved:
            raise HTTPException(422, "Review the exact source before saving.")
        async with db.transaction():
            key = await scope(db, body, user["id"], True)
            await evidence(db, key, body.notebook_id, body.article, body.scenario_id)
            did = await db.fetchval(
                """INSERT INTO decks(workspace_id,project_id,scenario_id,notebook_id,article,approved_by,outline)
                 VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING id""",
                *key,
                body.scenario_id,
                body.notebook_id,
                body.article,
                user["id"],
                body.outline.model_dump_json(),
            )
            return {"id": did}

    @router.post("/decks")
    async def listing(body: Project, user: User, db: Db) -> list[dict[str, Any]]:
        key = await scope(db, body, user["id"])
        rows = await db.fetch(
            "SELECT id,outline,notebook_id,article,scenario_id,approved_at FROM decks WHERE workspace_id=$1 AND project_id=$2 ORDER BY approved_at DESC LIMIT 50",
            *key,
        )
        return [{**dict(r), "outline": json.loads(r["outline"])} for r in rows]

    @router.post("/export-deck")
    async def export(body: Deck, user: User, db: Db) -> dict[str, Any]:
        import asyncio

        from .exports import issue
        from .finance import Assumptions
        from .presentation import build

        key = await scope(db, body, user["id"])
        row = await db.fetchrow(
            "SELECT * FROM decks WHERE workspace_id=$1 AND project_id=$2 AND id=$3",
            *key,
            body.deck_id,
        )
        if not row:
            raise HTTPException(404, "Unknown deck")
        source, case = await evidence(
            db, key, row["notebook_id"], row["article"], row["scenario_id"]
        )
        payload = await asyncio.to_thread(
            build,
            Outline.model_validate_json(row["outline"]),
            source,
            Assumptions.model_validate(case),
        )
        return await issue(
            db,
            key,
            user["id"],
            "investor-brief.pptx",
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            payload,
        )
