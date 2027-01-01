"""Conservative sentence matching against an immutable project notebook."""

import json
import re
from collections.abc import Callable
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import StringConstraints

from .plans import scope
from .workspaces import Project


class Book(Project):
    notebook_id: UUID


class Check(Book):
    statement: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=3, max_length=600, pattern=r"^[^\x00]+$"
        ),
    ]


number = re.compile(r"(?<![\w.,])[-+]?\d+(?:,\d{3})*(?:\.\d+)?(?!\w)")


def signature(text: str) -> tuple[str, list[Decimal]]:
    normalized = " ".join(text.split()).removesuffix(".")
    values = [Decimal(m.group().replace(",", "")) for m in number.finditer(normalized)]
    return number.sub("\x00", normalized), values


def assess(statement: str, articles: list[dict[str, Any]]) -> dict[str, Any]:
    target, values = signature(statement)
    evidence = []
    stances = set()
    for index, a in enumerate(articles):
        if a["state"] != "excerpt":
            continue
        excerpt = a["excerpt"]
        for match in re.finditer(r"\S.*?(?:[.!?](?=\s|$)|$)", excerpt):
            quote = match.group()
            shape, reported = signature(quote)
            if shape != target:
                continue
            if values == reported:
                stance = "support"
            elif (
                len(values) == 1
                and len(reported) == 1
                and re.search(r"[a-zA-Z]", target)
            ):
                stance = "contradiction"
            else:
                stance = "uncertain"
            stances.add(stance)
            evidence.append(
                {
                    "index": index,
                    "quote": quote,
                    "start": match.start(),
                    "end": match.end(),
                    "stance": stance,
                }
            )
    status = "uncertain"
    if "contradiction" in stances:
        status = "conflict" if "support" in stances else "contradicted"
    elif stances == {"support"}:
        status = "supported"
    return {
        "status": status,
        "review": status != "supported",
        "unsupported_number": bool(re.search(r"\d", statement))
        and "support" not in stances,
        "evidence": evidence,
    }


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    async def articles(
        db: Any, body: Book, user: dict[str, Any], write: bool
    ) -> list[dict[str, Any]]:
        key = await scope(db, body, user["id"], write)
        result = await db.fetchval(
            "SELECT articles FROM notebooks WHERE workspace_id=$1 AND project_id=$2 AND id=$3",
            *key,
            body.notebook_id,
        )
        if result is None:
            raise HTTPException(404, "Notebook unavailable")
        return list(json.loads(result))

    @router.post("/check-claim")
    async def check(body: Check, user: User, db: Db) -> dict[str, Any]:
        async with db.transaction():
            result = assess(body.statement, await articles(db, body, user, True))
            await db.execute(
                """INSERT INTO claims(workspace_id,project_id,notebook_id,author,statement,assessment)
               VALUES($1,$2,$3,$4,$5,$6) ON CONFLICT(notebook_id,statement) DO NOTHING""",
                body.workspace_id,
                body.project_id,
                body.notebook_id,
                user["id"],
                body.statement,
                json.dumps(result),
            )
            return result

    @router.post("/claims")
    async def listing(body: Book, user: User, db: Db) -> list[dict[str, Any]]:
        await articles(db, body, user, False)
        rows = await db.fetch(
            """SELECT id,statement,assessment,created_at FROM claims WHERE workspace_id=$1 AND project_id=$2 AND notebook_id=$3 ORDER BY created_at DESC LIMIT 100""",
            body.workspace_id,
            body.project_id,
            body.notebook_id,
        )
        return [
            {**dict(row), "assessment": json.loads(row["assessment"])} for row in rows
        ]
