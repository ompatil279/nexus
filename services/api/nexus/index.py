"""Durable local Qdrant collections. Passage text remains in PostgreSQL."""

import fcntl
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID, uuid5

from .encoder import BASE, embed

Scope = tuple[UUID, UUID]
collection = "minilm_v1"


@dataclass(frozen=True)
class Passage:
    source: UUID
    name: str
    version: int
    location: str
    offset: int
    text: str

    @property
    def id(self) -> str:
        return str(uuid5(self.source, f"{self.location}/{self.offset}"))


def chunks(
    sid: UUID, name: str, version: int, pages: list[dict[str, str]]
) -> Iterator[Passage]:
    for page in pages:
        text = page["text"]
        start = 0
        while start < len(text):
            end = min(start + 640, len(text))
            if end < len(text):
                boundary = max(
                    text.rfind(" ", start + 400, end),
                    text.rfind("\n", start + 400, end),
                )
                if boundary > 0:
                    end = boundary
            if text[start:end].strip():
                yield Passage(
                    sid, name, version, page["location"], start, text[start:end]
                )
            if end == len(text):
                break
            start = end - 96


def directory(scope: Scope) -> Path:
    return (
        Path(os.getenv("NEXUS_INDEX", str(BASE / "indexes")))
        / str(scope[0])
        / str(scope[1])
    )


@contextmanager
def opened(scope: Scope) -> Iterator[Any]:
    from qdrant_client import QdrantClient, models

    root = directory(scope)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (root / "access.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        client = QdrantClient(path=str(root / "data"))
        try:
            if not client.collection_exists(collection):
                client.create_collection(
                    collection,
                    vectors_config=models.VectorParams(
                        size=384, distance=models.Distance.COSINE
                    ),
                )
            yield client
        finally:
            client.close()


def purge(scope: Scope, sid: UUID) -> None:
    if not directory(scope).exists():
        return
    from qdrant_client import models

    with opened(scope) as client:
        client.delete(
            collection,
            points_selector=models.Filter(
                must=[
                    models.FieldCondition(
                        key="source", match=models.MatchValue(value=str(sid))
                    )
                ]
            ),
            wait=True,
        )


def index(client: Any, parts: list[Passage]) -> None:
    from qdrant_client import models

    for i in range(0, len(parts), 64):
        batch = parts[i : i + 64]
        existing = {
            str(p.id)
            for p in client.retrieve(
                collection,
                ids=[p.id for p in batch],
                with_payload=False,
                with_vectors=False,
            )
        }
        missing = [p for p in batch if p.id not in existing]
        if not missing:
            continue
        vectors = embed([p.text for p in missing])
        client.upsert(
            collection,
            points=[
                models.PointStruct(id=p.id, vector=v, payload={"source": str(p.source)})
                for p, v in zip(missing, vectors, strict=True)
            ],
            wait=True,
        )
