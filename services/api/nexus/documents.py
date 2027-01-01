"""Strict rich text schema and append-only project documents."""

import json
import re
from collections.abc import Callable
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, StringConstraints

from .plans import scope
from .workspaces import Project, access

Content = dict[str, Any]


class Document(Project):
    document_id: UUID


class Save(Document):
    title: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=100,
            pattern=r"^[^\x00-\x1f]+$",
        ),
    ]
    revision: int = Field(ge=0, strict=True)
    content: Content


def validate(doc: Content) -> None:
    def require(ok: bool) -> None:
        if not ok:
            raise ValueError("Unsupported document structure")

    def children(item: Content) -> list[Content]:
        raw = item.get("content", [])
        if not isinstance(raw, list) or not all(isinstance(c, dict) for c in raw):
            raise ValueError
        return raw

    def paragraph(p: Content) -> None:
        require(p["type"] in ("paragraph", "heading"))
        if p["type"] == "heading":
            require(p["attrs"] in ({"level": 1}, {"level": 2}))
        for run in children(p):
            require(
                run["type"] == "text"
                and isinstance(run["text"], str)
                and bool(run["text"])
            )
            require(
                isinstance(run.get("marks", []), list)
                and all(
                    mark in ({"type": "bold"}, {"type": "italic"})
                    for mark in run.get("marks", [])
                )
            )

    raw = json.dumps(doc, ensure_ascii=False)
    require(
        len(raw.encode()) <= 500000 and doc["type"] == "doc" and len(children(doc)) > 0
    )
    for block in children(doc):
        if block["type"] == "table":
            rows = children(block)
            require(1 <= len(rows) <= 500)
            cols = len(children(rows[0]))
            require(1 <= cols <= 8)
            for row in rows:
                require(row["type"] == "tableRow" and len(children(row)) == cols)
                for cell in children(row):
                    require(
                        cell["type"] in ("tableCell", "tableHeader")
                        and bool(children(cell))
                    )
                    attrs = cell.get("attrs", {})
                    require(
                        attrs.get("colspan", 1) == 1 and attrs.get("rowspan", 1) == 1
                    )
                    for p in children(cell):
                        paragraph(p)
                    require(
                        sum(len(r["text"]) for p in children(cell) for r in children(p))
                        <= 320
                    )
        elif block["type"] == "pageBreak":
            require(not children(block))
        elif block["type"] == "citation":
            attrs = block["attrs"]
            require(
                isinstance(attrs["id"], str)
                and bool(re.fullmatch(r"[0-9a-f-]{36}/[0-5]", attrs["id"]))
            )
            require(not children(block))
        else:
            paragraph(block)

    def scrub(item: Any) -> None:
        if isinstance(item, dict):
            require(
                not set(item).difference({"type", "content", "attrs", "marks", "text"})
            )
            if "attrs" in item:
                require(isinstance(item["attrs"], dict))
                kind = item["type"]
                if kind == "citation":
                    require(set(item["attrs"]) == {"id"})
                elif kind in ("tableCell", "tableHeader"):
                    require(
                        not set(item["attrs"]).difference(
                            {"colspan", "rowspan", "colwidth", "align"}
                        )
                    )
                    require(
                        item["attrs"].get("colwidth") is None
                        and item["attrs"].get("align") is None
                    )
                else:
                    require(kind == "heading")
            for key in ("content", "marks", "text", "type"):
                if key in item:
                    scrub(item[key])
        elif isinstance(item, list):
            for child in item:
                scrub(child)
        else:
            require(
                isinstance(item, str) and not re.search(r"[\x00-\x08\x0b-\x1f]", item)
            )

    scrub(doc)


async def sources(db: Any, key: tuple[UUID, UUID]) -> dict[str, Content]:
    rows = await db.fetch(
        "SELECT id,articles,sample FROM notebooks WHERE workspace_id=$1 AND project_id=$2 ORDER BY created_at DESC",
        *key,
    )
    return {
        f"{row['id']}/{i}": {**a, "sample": row["sample"]}
        for row in rows
        for i, a in enumerate(json.loads(row["articles"]))
        if a["state"] == "excerpt"
    }


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    @router.post("/documents")
    async def listing(body: Project, user: User, db: Db) -> Content:
        key = await scope(db, body, user["id"])
        rows = await db.fetch(
            """SELECT DISTINCT ON(document_id) document_id,title,revision,saved_at FROM document_revisions WHERE workspace_id=$1 AND project_id=$2 ORDER BY document_id,revision DESC""",
            *key,
        )
        return {
            "items": [dict(r) for r in rows],
            "sources": await sources(db, key),
            "editable": (await access(db, key[0], user["id"]))["role"] != "member",
        }

    @router.post("/document")
    async def read(body: Document, user: User, db: Db) -> list[Content]:
        key = await scope(db, body, user["id"])
        rows = await db.fetch(
            "SELECT revision,title,content,author,saved_at FROM document_revisions WHERE workspace_id=$1 AND project_id=$2 AND document_id=$3 ORDER BY revision DESC LIMIT 20",
            *key,
            body.document_id,
        )
        return [{**dict(r), "content": json.loads(r["content"])} for r in rows]

    @router.post("/save-document")
    async def save(body: Save, user: User, db: Db) -> Content:
        try:
            validate(body.content)
        except (
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
            RecursionError,
            OverflowError,
        ) as exc:
            raise HTTPException(
                422, "Check the document structure and table limits."
            ) from exc
        async with db.transaction():
            key = await scope(db, body, user["id"], True)
            refs = await sources(db, key)
            if any(
                block["attrs"]["id"] not in refs
                for block in body.content["content"]
                if block["type"] == "citation"
            ):
                raise HTTPException(422, "Unknown project citation.")
            revision = (
                await db.fetchval(
                    "SELECT max(revision) FROM document_revisions WHERE workspace_id=$1 AND project_id=$2 AND document_id=$3",
                    *key,
                    body.document_id,
                )
                or 0
            )
            if revision != body.revision:
                raise HTTPException(
                    409, "A newer version exists. Preserve your edits before reloading."
                )
            await db.execute(
                "INSERT INTO document_revisions(workspace_id,project_id,document_id,revision,title,content,author) VALUES($1,$2,$3,$4,$5,$6,$7)",
                *key,
                body.document_id,
                revision + 1,
                body.title,
                json.dumps(body.content),
                user["id"],
            )
            return {"revision": revision + 1}
