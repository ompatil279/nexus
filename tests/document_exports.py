import asyncio
import hashlib
import io
import os
from uuid import uuid4

import asyncpg
from dashboard import account
from docx import Document
from durable import setup
from pypdf import PdfReader

c, scope, _ = setup()
c.post("sample-research", json=scope).raise_for_status()
source = next(iter(c.post("documents", json=scope).json()["sources"]))


def para(s):
    return {"type": "paragraph", "content": [{"type": "text", "text": s}]}


rows = [
    {
        "type": "tableRow",
        "content": [
            {"type": "tableHeader" if i == 0 else "tableCell", "content": [para(value)]}
            for value in (["Item", "Status"] if i == 0 else [f"Record {i}", "Reviewed"])
        ],
    }
    for i in range(121)
]
content = {
    "type": "doc",
    "content": [
        para("Summary"),
        {"type": "citation", "attrs": {"id": source}},
        {"type": "pageBreak"},
        {"type": "table", "content": rows},
    ],
}
doc = {**scope, "document_id": str(uuid4())}
save = {**doc, "revision": 0, "title": "Quality review", "content": content}
assert (
    c.post(
        "save-document",
        json={**save, "content": {"type": "doc", "content": [{"type": "script"}]}},
    ).status_code
    == 422
)
assert (
    c.post(
        "save-document",
        json={
            **save,
            "content": {
                "type": "doc",
                "content": [{"type": "citation", "attrs": {"id": f"{uuid4()}/0"}}],
            },
        },
    ).status_code
    == 422
)
c.post("save-document", json=save).raise_for_status()


async def expire(token):
    db = await asyncpg.connect(os.environ["DATABASE_URL"])
    await db.execute(
        "UPDATE private_exports SET expires_at=now()-interval '1 second' WHERE digest=$1",
        hashlib.sha256(token.encode()).digest(),
    )
    await db.close()


other = account()
for fmt in ("pdf", "md", "docx"):
    grant = (
        c.post(
            "export-document", json={**doc, "revision": 1, "format": fmt}, timeout=30
        )
        .raise_for_status()
        .json()
    )
    token = {"token": grant["token"]}
    assert other.post("download", json=token).status_code == 404
    result = c.post("download", json=token).raise_for_status()
    assert "no-store" in result.headers["cache-control"]
    data = result.content
    if fmt == "pdf":
        pages = PdfReader(io.BytesIO(data)).pages
        assert len(pages) >= 4
        assert (
            "Sample data" in pages[0].extract_text()
            and "Record 1" not in pages[0].extract_text()
        )
        assert "Record 120" in pages[-1].extract_text()
        assert all("Status" in p.extract_text() for p in pages[1:])
        print(len(pages), "PDF pages")
    elif fmt == "docx":
        word = Document(io.BytesIO(data))
        assert len(word.tables[0].rows) == 121
        assert "Record 120" in word.tables[0].rows[-1].cells[0].text
        assert (
            "Sample data" in word.paragraphs[2].text
            and 'w:type="page"' in word._element.xml
        )
    else:
        assert (
            "| Record 120 | Reviewed |" in data.decode()
            and "<!-- pagebreak -->" in data.decode()
            and b"Sample data" in data
        )
    asyncio.run(expire(grant["token"]))
    assert c.post("download", json=token).status_code == 404
    print(fmt, "reopened, private expiry passed")
