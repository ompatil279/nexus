"""Run separately on the dedicated Docker host."""

import asyncio
import re
from typing import Any

import asyncpg

from .health import Settings
from .jobs import expire
from .sandbox import run


async def process(db: Any) -> bool:
    async with db.transaction():
        await expire(db)
        job = await db.fetchrow("""SELECT j.id,v.source FROM code_jobs j
            JOIN code_versions v USING(workspace_id,project_id,path,revision)
            JOIN workspaces w ON w.id=j.workspace_id
            JOIN memberships m ON m.organization_id=w.organization_id AND m.user_id=j.actor
            WHERE j.state='queued' AND j.approved_at>now()-interval '10 seconds'
            AND m.role IN ('owner','admin') ORDER BY j.approved_at LIMIT 1 FOR UPDATE OF j SKIP LOCKED""")
        if not job:
            return False
        await db.execute(
            "UPDATE code_jobs SET started_at=now(),state='running' WHERE id=$1",
            job["id"],
        )
    result = await run(job["source"])
    clean = re.sub(
        r"(?i)\b(password|token|secret|api[_-]?key|bearer)[ =:]+\S+",
        r"\1 [redacted]",
        result.output,
    )
    await db.execute(
        """UPDATE code_jobs SET state=$2,output=$3,truncated=$4,exit_code=$5
        WHERE id=$1 AND state='running'""",
        job["id"],
        result.state,
        clean,
        result.truncated,
        result.exit_code,
    )
    return True


async def main() -> None:
    settings = Settings()  # type: ignore[call-arg]
    db = await asyncpg.connect(settings.database_url.get_secret_value())
    try:
        while True:
            if not await process(db):
                await asyncio.sleep(0.5)
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
