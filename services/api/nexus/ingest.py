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
from .index import purge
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
        r = await db.fetchrow("""SELECT * FROM sources WHERE retry_at <= now() AND (state IN ('queued','deleting')
            OR (state='uploading' AND created_at<now()-interval '15 minutes'))
            ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1""")
        if not r:
            return False
        key = (r["workspace_id"], r["project_id"], r["id"])
        try:
            await process(db, settings, r, key)
        except (OSError, HTTPError, MinioException):
            failed = r["state"] == "queued" and r["attempts"] >= 4
            await db.execute(
                """UPDATE sources SET attempts=attempts+1,
                 retry_at=now()+make_interval(secs=>least(300,5*power(2,least(attempts,6)))),
                 state=CASE WHEN $4 THEN 'failed' ELSE state END,
                 failure=CASE WHEN $4 THEN 'Storage unavailable after five attempts' ELSE 'Storage unavailable. Retrying.' END
                 WHERE """
                + where,
                *key,
                failed,
            )
        return True


async def process(db: Any, settings: Storage, r: Any, key: tuple[Any, ...]) -> None:
    if r["state"] != "queued":
        await asyncio.to_thread(purge, (r["workspace_id"], r["project_id"]), r["id"])
        await asyncio.to_thread(
            settings.client().remove_object, settings.vault_bucket, path(*key)
        )
        await db.execute("DELETE FROM sources WHERE " + where, *key)
        return
    try:
        pages = await asyncio.to_thread(
            parse,
            settings,
            path(*key),
            r["name"].rsplit(".", 1)[1].lower(),
            r["digest"],
        )
        await db.execute(
            "UPDATE sources SET state='ready',pages=$4,failure=NULL WHERE " + where,
            *key,
            pages,
        )
    except (ValueError, subprocess.SubprocessError):
        await db.execute(
            "UPDATE sources SET state='failed',failure='Unreadable, unsupported or over the extraction limit' WHERE "
            + where,
            *key,
        )
    return


async def main() -> None:
    settings = Storage()  # type: ignore[call-arg]
    db = await asyncpg.connect(Settings().database_url.get_secret_value())  # type: ignore[call-arg]
    try:
        while True:
            if not await tick(db, settings):
                await asyncio.sleep(1)
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
