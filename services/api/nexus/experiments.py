import asyncio
import json
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from .datasets import Upload, profile, read
from .plans import scope
from .workspaces import Project


class Study(Upload):
    target: str = Field(min_length=1, max_length=80)
    features: list[str] = Field(min_length=1, max_length=39)
    mode: Literal["regression", "classification"]


def run(body: Study) -> tuple[str, dict[str, Any]]:
    from .baselines import evaluate, record

    digest, rows = read(body)
    summary = evaluate(rows, body.target, body.features, body.mode)
    root = Path(".nexus/mlflow") / str(body.workspace_id) / str(body.project_id)
    summary["run"] = record(root, digest, summary)
    return digest, summary


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]
    slots = asyncio.Semaphore(1)

    @router.post("/profile-data")
    async def inspect(body: Upload, user: User, db: Db) -> dict[str, Any]:
        await scope(db, body, user["id"])
        try:
            async with slots:
                digest, rows = await asyncio.to_thread(read, body)
                result = await asyncio.to_thread(profile, rows)
                return {"fingerprint": digest, **result}
        except Exception as exc:
            raise HTTPException(
                422, "Invalid dataset. Use plain CSV or XLSX with unique headers."
            ) from exc

    @router.post("/evaluate")
    async def train(body: Study, user: User, db: Db) -> dict[str, Any]:
        await scope(db, body, user["id"], True)
        try:
            async with slots:
                digest, result = await asyncio.to_thread(run, body)
        except ValueError as exc:
            raise HTTPException(
                422, "Check numeric predictors, label balance and sample size."
            ) from exc
        except Exception as exc:
            raise HTTPException(503, "Local evaluation unavailable.") from exc
        async with db.transaction():
            key = await scope(db, body, user["id"], True)
            await db.execute(
                "INSERT INTO evaluations(workspace_id,project_id,author,fingerprint,result) VALUES($1,$2,$3,$4,$5)",
                *key,
                user["id"],
                digest,
                json.dumps(result),
            )
        return result

    @router.post("/evaluations")
    async def history(body: Project, user: User, db: Db) -> list[dict[str, Any]]:
        key = await scope(db, body, user["id"])
        rows = await db.fetch(
            "SELECT created_at,fingerprint,result FROM evaluations WHERE workspace_id=$1 AND project_id=$2 ORDER BY created_at DESC LIMIT 10",
            *key,
        )
        return [{**dict(row), "result": json.loads(row["result"])} for row in rows]
