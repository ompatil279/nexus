"""Project-private object storage. File contents never enter the event stream."""

import asyncio
import hashlib
import io
import re
from collections.abc import Callable
from typing import Annotated, Any
from urllib.parse import unquote
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from minio import Minio
from minio.error import MinioException
from pydantic import SecretStr
from pydantic_settings import BaseSettings
from urllib3 import PoolManager
from urllib3.exceptions import HTTPError

from .plans import scope
from .workspaces import Project

limit = 5 * 1024 * 1024
fields = "id,name,version,digest,bytes,state,failure,created_at,uploader"
pair = "workspace_id=$1 AND project_id=$2"
where = pair + " AND id=$3"


class Storage(BaseSettings):
    vault_endpoint: str = "127.0.0.1:9000"
    vault_tls: bool = True
    vault_access: SecretStr
    vault_secret: SecretStr
    vault_bucket: str = "nexus-private"

    def client(self) -> Minio:
        return Minio(
            self.vault_endpoint,
            access_key=self.vault_access.get_secret_value(),
            secret_key=self.vault_secret.get_secret_value(),
            secure=self.vault_tls,
            region="us-east-1",
            http_client=PoolManager(timeout=10, retries=False),
        )


def path(wid: UUID, pid: UUID, sid: UUID) -> str:
    return f"{wid}/{pid}/{sid}"


def upload(key: str, data: bytes) -> None:
    settings = Storage()  # type: ignore[call-arg]
    settings.client().put_object(
        settings.vault_bucket, key, io.BytesIO(data), len(data)
    )


def filename(name: str) -> str:
    if not re.fullmatch(
        r"[\w (.)-]{1,170}\.(pdf|docx|pptx|xlsx|csv|txt|md)", name, re.IGNORECASE
    ) or name.startswith((".", " ")):
        raise HTTPException(422, "Unsupported file name or format")
    return name


class Source(Project):
    source_id: UUID


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    @router.post("/sources")
    async def sources(body: Project, user: User, db: Db) -> list[dict[str, Any]]:
        key = await scope(db, body, user["id"])
        return [
            dict(r)
            for r in await db.fetch(
                f"SELECT {fields} FROM sources WHERE "
                + pair
                + " ORDER BY created_at DESC LIMIT 100",
                *key,
            )
        ]

    @router.post("/upload-source")
    async def store(
        workspace_id: UUID,
        project_id: UUID,
        name: Annotated[str, Header(alias="x-source-name")],
        request: Request,
        user: User,
        db: Db,
    ) -> dict[str, Any]:
        name = filename(unquote(name))
        body = Project(workspace_id=workspace_id, project_id=project_id)
        await scope(db, body, user["id"], True)
        data = bytearray()
        async for part in request.stream():
            if len(data) + len(part) > limit:
                raise HTTPException(413, "Limit is 5 MiB per file")
            data.extend(part)
        if not data:
            raise HTTPException(422, "Empty file")
        digest = hashlib.sha256(data).hexdigest()
        async with db.transaction():
            key = await scope(db, body, user["id"], True)
            old = await db.fetchrow(
                f"SELECT {fields} FROM sources WHERE " + pair + " AND digest=$3",
                *key,
                digest,
            )
            if old:
                if old["state"] in ("uploading", "deleting"):
                    raise HTTPException(409, "Storage operation in progress")
                return {**dict(old), "duplicate": True}
            sid = await db.fetchval(
                """INSERT INTO sources(workspace_id,project_id,name,version,digest,bytes,uploader)
            SELECT $1,$2,$3,coalesce(max(version),0)+1,$4,$5,$6 FROM sources WHERE workspace_id=$1 AND project_id=$2 AND name=$3 RETURNING id""",
                *key,
                name,
                digest,
                len(data),
                user["id"],
            )
        try:
            await asyncio.to_thread(upload, path(*key, sid), bytes(data))
        except (ValueError, OSError, MinioException, HTTPError):
            await db.execute(
                "UPDATE sources SET state='deleting' WHERE " + where, *key, sid
            )
            raise HTTPException(503, "Private storage unavailable") from None
        row = await db.fetchrow(
            "UPDATE sources SET state='queued' WHERE "
            + where
            + " AND state='uploading' RETURNING "
            + fields,
            *key,
            sid,
        )
        if not row:
            raise HTTPException(409, "Upload expired")
        return {**dict(row), "duplicate": False}

    @router.post("/delete-source")
    async def delete(body: Source, user: User, db: Db) -> dict[str, bool]:
        async with db.transaction():
            key = await scope(db, body, user["id"], True)
            if not await db.fetchval(
                "UPDATE sources SET state='deleting',pages=NULL,failure=NULL WHERE "
                + where
                + " AND state!='uploading' RETURNING id",
                *key,
                body.source_id,
            ):
                raise HTTPException(409, "Source unavailable or uploading")
        return {"scheduled": True}
