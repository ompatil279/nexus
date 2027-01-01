"""Render immutable project snapshots, then issue viewer-bound grants."""

import asyncio
import hashlib
import io
import json
import re
import secrets
from collections.abc import Callable
from html import escape
from typing import Annotated, Any, Literal
from uuid import UUID

from docx import Document as Word
from docx.oxml import OxmlElement
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, SecretStr
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)

from .documents import Content, Document, sources
from .plans import scope
from .workspaces import Project

formats = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "md": "text/markdown",
}


class Export(Document):
    revision: int = Field(strict=True, ge=1, le=2147483647)
    format: Literal["pdf", "docx", "md"]


class Ticket(BaseModel):
    token: SecretStr


def safe(text: str) -> str:
    return re.sub(r"([\\|*_#\[\]~>\x60])", r"\\\1", escape(text, quote=False))


def runs(block: Content) -> list[Content]:
    return list(block.get("content", []))


def text(block: Content, markdown: bool = False) -> str:
    parts = []
    for run in runs(block):
        value = run["text"]
        if markdown:
            value = safe(value)
            for mark in run.get("marks", []):
                token = "**" if mark["type"] == "bold" else "*"
                value = f"{token}{value}{token}"
        parts.append(value)
    return "".join(parts)


def grid(block: Content, markdown: bool = False) -> list[list[str]]:
    return [
        [" ".join(text(p, markdown) for p in runs(cell)) for cell in runs(row)]
        for row in runs(block)
    ]


def render(title: str, doc: Content, refs: dict[str, Content], fmt: str) -> bytes:
    blocks = []
    for b in runs(doc):
        if b["type"] == "citation":
            s = refs[b["attrs"]["id"]]
            location = "Sample data" if s["sample"] else s["url"]
            b = {
                "type": "citation",
                "content": [
                    {
                        "type": "text",
                        "text": f"{s['excerpt']} — {s['title']} ({location}, {s['checked'][:10]})",
                    }
                ],
            }
        blocks.append(b)
    out = io.BytesIO()
    if fmt == "md":
        lines = ["# " + safe(title)]
        for b in blocks:
            kind = b["type"]
            if kind == "table":
                data = grid(b, True)
                data.insert(1, ["---"] * len(data[0]))
                lines.append("\n".join("| " + " | ".join(row) + " |" for row in data))
            elif kind == "pageBreak":
                lines.append("<!-- pagebreak -->")
            else:
                prefix = {"heading": "## ", "citation": "> "}.get(kind, "")
                lines.append(prefix + text(b, True))
        return "\n\n".join(lines).encode()
    if fmt == "docx":
        word = Word()
        word.add_heading(title, 0)
        for b in blocks:
            kind = b["type"]
            if kind == "table":
                data = grid(b)
                table = word.add_table(rows=len(data), cols=len(data[0]))
                table.style = "Table Grid"
                for row, values in zip(table.rows, data, strict=True):
                    for cell, value in zip(row.cells, values, strict=True):
                        cell.text = value
                table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
            elif kind == "pageBreak":
                word.add_page_break()  # type: ignore[no-untyped-call]
            else:
                p = word.add_paragraph(
                    style={"heading": "Heading 2", "citation": "Quote"}.get(
                        kind, "Normal"
                    )
                )
                for run in runs(b):
                    part = p.add_run(run["text"])
                    for mark in run.get("marks", []):
                        if mark["type"] == "bold":
                            part.bold = True
                        else:
                            part.italic = True
        word.save(out)
    else:
        styles = getSampleStyleSheet()
        pdf = SimpleDocTemplate(
            out,
            pagesize=A4,
            leftMargin=44,
            rightMargin=44,
            topMargin=50,
            bottomMargin=50,
            title=title,
        )
        story: list[Any] = [Paragraph(escape(title), styles["Title"])]
        for b in blocks:
            kind = b["type"]
            if kind == "table":
                cells = [
                    [Paragraph(escape(value), styles["BodyText"]) for value in row]
                    for row in grid(b)
                ]
                table_style = TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#deddf9")),
                        ("GRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#9fa9c4")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ]
                )
                story.append(
                    LongTable(
                        cells,
                        colWidths=[(pdf.width - 12) / len(cells[0])] * len(cells[0]),
                        repeatRows=1,
                        splitInRow=1,
                        style=table_style,
                    )
                )
            elif kind == "pageBreak":
                story.append(PageBreak())
            else:
                chunks = []
                for run in runs(b):
                    value = escape(run["text"])
                    for mark in run.get("marks", []):
                        tag = "b" if mark["type"] == "bold" else "i"
                        value = f"<{tag}>{value}</{tag}>"
                    chunks.append(value)
                style = {"heading": "Heading2", "citation": "Italic"}.get(
                    kind, "BodyText"
                )
                story.extend([Paragraph("".join(chunks), styles[style]), Spacer(1, 7)])
        pdf.build(story)
    return out.getvalue()


def digest(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


async def issue(
    db: Any, key: tuple[UUID, UUID], uid: UUID, name: str, mime: str, payload: bytes
) -> dict[str, Any]:
    token = secrets.token_urlsafe(32)
    await db.execute("DELETE FROM private_exports WHERE expires_at<=now()")
    expires = await db.fetchval(
        """INSERT INTO private_exports(digest,user_id,workspace_id,project_id,filename,content_type,payload)
        VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING expires_at""",
        digest(token),
        uid,
        *key,
        name,
        mime,
        payload,
    )
    return {"token": token, "expires_at": expires, "filename": name}


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]
    slots = asyncio.Semaphore(2)

    @router.post("/export-document")
    async def export(body: Export, user: User, db: Db) -> dict[str, Any]:
        key = await scope(db, body, user["id"])
        row = await db.fetchrow(
            "SELECT title,content FROM document_revisions WHERE workspace_id=$1 AND project_id=$2 AND document_id=$3 AND revision=$4",
            *key,
            body.document_id,
            body.revision,
        )
        if not row:
            raise HTTPException(404, "Document revision unavailable")
        async with slots:
            payload = await asyncio.to_thread(
                render,
                row["title"],
                json.loads(row["content"]),
                await sources(db, key),
                body.format,
            )
        return await issue(
            db,
            key,
            user["id"],
            f"report-v{body.revision}.{body.format}",
            formats[body.format],
            payload,
        )

    @router.post("/download")
    async def download(body: Ticket, user: User, db: Db) -> Response:
        row = await db.fetchrow(
            "SELECT * FROM private_exports WHERE digest=$1 AND user_id=$2 AND expires_at>now()",
            digest(body.token.get_secret_value()),
            user["id"],
        )
        if not row:
            raise HTTPException(404, "Private download unavailable or expired.")
        await scope(
            db,
            Project(workspace_id=row["workspace_id"], project_id=row["project_id"]),
            user["id"],
        )
        return Response(
            content=row["payload"],
            media_type=row["content_type"],
            headers={
                "Content-Disposition": f'attachment; filename="{row["filename"]}"',
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )
