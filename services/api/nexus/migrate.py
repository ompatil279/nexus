"""Apply immutable SQL migrations in one locked PostgreSQL transaction."""

import asyncio
import hashlib
from pathlib import Path

import asyncpg

from .health import Settings


async def migrate() -> None:
    settings = Settings()  # type: ignore[call-arg]
    db = await asyncpg.connect(settings.database_url.get_secret_value())
    try:
        async with db.transaction():
            await db.execute("SELECT pg_advisory_xact_lock(42110)")
            await db.execute(
                "CREATE TABLE IF NOT EXISTS schema_history (name text PRIMARY KEY, checksum text NOT NULL)"
            )
            for file in sorted(
                (Path(__file__).resolve().parents[3] / "database/migrations").glob(
                    "*.sql"
                )
            ):
                sql = file.read_text(encoding="utf8")
                digest = hashlib.sha256(sql.encode()).hexdigest()
                prior = await db.fetchval(
                    "SELECT checksum FROM schema_history WHERE name=$1", file.name
                )
                if prior is None:
                    await db.execute(sql)
                    await db.execute(
                        "INSERT INTO schema_history VALUES ($1,$2)", file.name, digest
                    )
                elif prior != digest:
                    raise RuntimeError(f"Migration changed: {file.name}")
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(migrate())
