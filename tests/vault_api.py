"""Dedicated test bucket only. The model and web app are not involved."""

import asyncio
import io
import json
import os
from unittest.mock import patch
from uuid import UUID

import asyncpg
import httpx
from dashboard import account, headers
from minio.error import S3Error
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from nexus.catalog import view
from nexus.ingest import tick
from nexus.main import create_app
from nexus.vault import Storage, path

settings = Storage()
s3 = settings.client()
bucket = settings.vault_bucket
assert bucket.startswith("test-")
if not s3.bucket_exists(bucket):
    s3.make_bucket(bucket)
client = account()
wid = client.post("create", json={"name": "Evidence"}).json()["id"]
pid = client.post("new-project", json={"workspace_id": wid, "name": "Report"}).json()[
    "id"
]
scope = {"workspace_id": wid, "project_id": pid}


assert client.post("source-catalog", json=scope).json() == []
assert (
    client.post("import-source", json={**scope, "label": "arbitrary"}).status_code
    == 404
)


def put(data, name="test.txt", c=client):
    return c.post(
        "upload-source", params=scope, headers={"x-source-name": name}, content=data
    )


assert put(b"test", c=account()).status_code == 403
assert put(b"", "x.md").status_code == 422
assert put(b"x", "../x.md").status_code == 422
assert put(b"x" * (5 * 1024 * 1024 + 1)).status_code == 413
one = put(b"first").raise_for_status().json()
assert not one["duplicate"] and one["version"] == 1
assert put(b"first").json()["id"] == one["id"]
assert put(b"second").json()["version"] == 2
items = client.post("sources", json=scope).json()
assert len(items) == 2
for item in items:
    key = path(UUID(wid), UUID(pid), UUID(item["id"]))
    assert s3.stat_object(bucket, key).size == item["bytes"]
print("Storage scope, validation, duplicate, size and version passed")


def pdf():
    out = io.BytesIO()
    doc = PdfWriter()
    page = doc.add_blank_page(400, 400)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 40 200 Td (Original test evidence) Tj ET")
    page[NameObject("/Contents")] = doc._add_object(stream)
    doc.write(out)
    return out.getvalue()


async def ingest():
    data = pdf()
    good = put(data, "brief.pdf").raise_for_status().json()
    assert put(data, "brief.pdf").json()["duplicate"]
    bad = put(b"%PDF-no-content", "broken.pdf").json()
    db = await asyncpg.connect(os.environ["DATABASE_URL"])
    with patch("nexus.ingest.parse", side_effect=OSError("offline")):
        assert await tick(db, settings)
    assert await db.fetchval("SELECT attempts FROM sources WHERE id=$1", one["id"]) == 1
    assert await tick(db, settings)
    assert await db.fetchval("SELECT count(*) FROM sources WHERE state='ready'") == 1
    await db.execute("UPDATE sources SET retry_at=now() WHERE id=$1", one["id"])
    for _ in range(3):
        assert await tick(db, settings)
    row = await db.fetchrow("SELECT pages,state FROM sources WHERE id=$1", good["id"])
    assert row["state"] == "ready", row
    assert "Original test evidence" in json.loads(row["pages"])[0]["text"]
    assert (
        await db.fetchval("SELECT state FROM sources WHERE id=$1", bad["id"])
        == "failed"
    )
    question = {**scope, "question": "What is the original test evidence?"}
    client.timeout = 60
    hit = (
        client.post("ask-vault", json=question)
        .raise_for_status()
        .json()["citations"][0]
    )
    assert hit["source"] == good["id"] and hit["location"] == "Page 1"
    delete = {**scope, "source_id": good["id"]}
    assert account().post("delete-source", json=delete).status_code == 403
    client.post("delete-source", json=delete).raise_for_status()
    assert await tick(db, settings)
    assert not await db.fetchval("SELECT 1 FROM sources WHERE id=$1", good["id"])
    assert (
        not client.post("ask-vault", json=question)
        .raise_for_status()
        .json()["citations"]
    )
    try:
        s3.stat_object(bucket, path(UUID(wid), UUID(pid), UUID(good["id"])))
    except S3Error as e:
        assert e.code in ("NoSuchKey", "NoSuchObject"), e
    else:
        raise AssertionError("Deleted source still exists")
    await db.execute("CREATE VIEW public.nexus_export AS SELECT 42 AS metric")
    try:
        os.environ["VAULT_FEEDS"] = json.dumps(
            [
                {
                    **scope,
                    "kind": "postgres",
                    "label": "metrics",
                    "location": os.environ["DATABASE_URL"],
                }
            ]
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app()),
            base_url="http://127.0.0.1:8000/auth/",
            headers=headers,
            cookies=client.cookies,
        ) as local:
            assert (await local.post("source-catalog", json=scope)).json() == [
                {"label": "metrics", "kind": "postgres"}
            ]
            item = (
                (await local.post("import-source", json={**scope, "label": "metrics"}))
                .raise_for_status()
                .json()
            )
            assert item["origin"] == "postgres/metrics"
            assert await tick(db, settings)
            assert (
                await db.fetchval("SELECT state FROM sources WHERE id=$1", item["id"])
                == "ready"
            )
        assert (await view(os.environ["DATABASE_URL"])).splitlines() == [
            b"metric",
            b"42",
        ]
    finally:
        await db.execute("DROP VIEW public.nexus_export")
    await db.close()
    print("PDF ingestion, page extraction, corrupt input and deletion passed")


asyncio.run(ingest())
