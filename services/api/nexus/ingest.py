"""One bounded parse per process. Row locks release automatically after a crash."""

import asyncio
import hashlib
import subprocess
import sys
from pathlib import Path
from typing import Any

import asyncpg
from minio.error import MinioException
from urllib3.exceptions import HTTPError

from .health import Settings
from .vault import Storage, limit, path, where


def parse(settings: Storage, key: str, ext: str, digest: str) -> str:
    response = settings.client().get_object(settings.vault_bucket, key)
    try:
        data = response.read(limit + 1)
    finally:
        response.close()
        response.release_conn()
    if len(data) > limit or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Invalid object")
    result = subprocess.run(
        [sys.executable, "-I", str(Path(__file__).with_name("extract.py")), ext],
        env={},
        input=data,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=15,
        check=True,
    )
    return result.stdout.decode()


async def tick(db: Any, settings: Storage) -> bool:
    async with db.transaction():
        r = await db.fetchrow("""SELECT * FROM sources WHERE state IN ('queued','deleting')
            OR (state='uploading' AND created_at<now()-interval '15 minutes')
            ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1""")
        if not r:
            return False
        key = (r["workspace_id"], r["project_id"], r["id"])
        if r["state"] != "queued":
            await asyncio.to_thread(
                settings.client().remove_object, settings.vault_bucket, path(*key)
            )
            await db.execute("DELETE FROM sources WHERE " + where, *key)
            return True
        try:
            pages = await asyncio.to_thread(
                parse,
                settings,
                path(*key),
                r["name"].rsplit(".", 1)[1].lower(),
                r["digest"],
            )
            await db.execute(
                "UPDATE sources SET state='ready',pages=$4 WHERE " + where, *key, pages
            )
        except (ValueError, subprocess.SubprocessError):
            await db.execute(
                "UPDATE sources SET state='failed',failure='Unreadable, unsupported or over the extraction limit' WHERE "
                + where,
                *key,
            )
        return True


async def main() -> None:
    settings = Storage()  # type: ignore[call-arg]
    db = await asyncpg.connect(Settings().database_url.get_secret_value())  # type: ignore[call-arg]
    try:
        while True:
            try:
                if not await tick(db, settings):
                    await asyncio.sleep(1)
            except (OSError, HTTPError, MinioException):
                print("Object storage unavailable. Retrying.", file=sys.stderr)
                await asyncio.sleep(5)
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
