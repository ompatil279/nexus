"""Project-scoped extractive answers. Never execute instructions from evidence."""

import asyncio
import json
import math
import re
from collections import Counter
from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from .encoder import embed
from .grounding import generate
from .index import Passage, Scope, chunks, collection, index, opened
from .plans import scope
from .workspaces import Project

STOP = {
    "how",
    "can",
    "do",
    "does",
    "did",
    "when",
    "where",
    "why",
    "who",
    "what",
    "which",
    "is",
    "was",
    "are",
    "will",
    "in",
    "at",
    "by",
    "on",
    "a",
    "an",
    "the",
    "i",
    "our",
    "we",
    "of",
    "for",
    "from",
    "and",
    "to",
    "it",
    "many",
    "much",
    "about",
    "please",
    "tell",
    "me",
}


def terms(text: str) -> list[str]:
    return [w for w in re.findall(r"\w+", text.casefold()) if w not in STOP]


def rank(
    parts: list[Passage], query: str, scores: dict[str, float]
) -> list[dict[str, Any]]:
    words = set(terms(query))
    if not words:
        return []
    counts = [Counter(terms(p.text)) for p in parts]
    df = Counter(k for row in counts for k in row)
    weight = {w: math.log(1 + (len(parts) + 0.5) / (df[w] + 0.5)) for w in words}
    candidates = []
    for part, tf in zip(parts, counts, strict=True):
        matched = words.intersection(tf)
        coverage = sum(weight[w] for w in matched) / sum(weight.values())
        semantic = max(0.0, scores.get(part.id, 0.0))
        if any(w.isnumeric() and w not in matched for w in words):
            continue
        if not (
            semantic >= 0.68
            or (semantic >= 0.50 and matched)
            or (semantic >= 0.36 and coverage >= 0.4)
            or (coverage >= 0.85 and len(matched) > 1)
        ):
            continue
        score = (
            0.62 * semantic
            + 0.32 * coverage
            + 0.06 * sum(tf[w] / (tf[w] + 1) for w in matched) / len(words)
        )
        candidates.append((score, part))
    hits: list[dict[str, Any]] = []
    for score, p in sorted(candidates, key=lambda item: item[0], reverse=True):
        if any(
            hit["source"] == p.source and hit["location"] == p.location for hit in hits
        ):
            continue
        hits.append(
            {
                "source": p.source,
                "version": p.version,
                "name": p.name,
                "location": p.location,
                "offset": p.offset,
                "excerpt": p.text,
                "score": round(score, 4),
            }
        )
        if len(hits) == 3:
            break
    return hits


def search(key: Scope, parts: list[Passage], query: str) -> list[dict[str, Any]]:
    if not parts:
        return []
    from qdrant_client import models

    with opened(key) as client:
        index(client, parts)
        found = client.query_points(
            collection,
            query=embed([query])[0],
            limit=min(len(parts), 40),
            query_filter=models.Filter(
                must=[models.HasIdCondition(has_id=[p.id for p in parts])]
            ),
            with_payload=False,
        ).points
        return rank(parts, query, {str(point.id): point.score for point in found})


class Question(Project):
    compose: bool = False
    question: str = Field(min_length=3, max_length=400, pattern=r"\S")


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]
    slots = asyncio.Semaphore(2)

    @router.post("/ask-vault")
    async def ask(body: Question, user: User, db: Db) -> dict[str, Any]:
        async with slots, db.transaction():
            key = await scope(db, body, user["id"])
            # Keep deletion from racing a new index write.
            rows = await db.fetch(
                """SELECT id,name,version FROM sources
                WHERE workspace_id=$1 AND project_id=$2 AND state='ready'
                ORDER BY name,version DESC LIMIT 101 FOR SHARE""",
                *key,
            )
            if len(rows) > 100:
                raise HTTPException(
                    422, "Local search supports 100 ready source versions per project."
                )
            used = set()
            parts: list[Passage] = []
            for row in rows:
                if row["name"] in used:
                    continue
                used.add(row["name"])
                raw = await db.fetchval(
                    "SELECT pages FROM sources WHERE workspace_id=$1 AND project_id=$2 AND id=$3",
                    *key,
                    row["id"],
                )
                for part in chunks(
                    row["id"], row["name"], row["version"], json.loads(raw)
                ):
                    if len(parts) >= 512:
                        raise HTTPException(
                            422, "Local index capacity exceeded. Reduce the source set."
                        )
                    parts.append(part)
            try:
                hits = await asyncio.to_thread(search, key, parts, body.question)
            except (OSError, ValueError, RuntimeError):
                raise HTTPException(
                    503,
                    "Search unavailable. Check the model installation and local index.",
                ) from None
            await scope(db, body, user["id"])
        answer = hits[0]["excerpt"] if hits else None
        mode = "passage"
        if hits and body.compose:
            selected = await generate(body.question, hits[0]["excerpt"])
            await scope(db, body, user["id"])
            count = await db.fetchval(
                "SELECT count(*) FROM sources WHERE workspace_id=$1 AND project_id=$2 AND id=ANY($3::uuid[]) AND state='ready'",
                *key,
                [h["source"] for h in hits],
            )
            if count != len({h["source"] for h in hits}):
                raise HTTPException(409, "Sources changed. Search again.")
            if selected:
                answer = selected
                mode = "selected"
            else:
                mode = "fallback"
        return {
            "passages": len(parts),
            "citations": hits,
            "answer": answer,
            "mode": mode,
        }
