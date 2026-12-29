import asyncio
from collections.abc import Awaitable, Callable
from time import perf_counter
from typing import Literal

import asyncpg
from fastapi import APIRouter, Response
from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings
from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff


class Settings(BaseSettings):
    web_origin: str = "http://127.0.0.1:3000"
    database_url: SecretStr
    redis_url: SecretStr
    probe_timeout: float = Field(default=1.5, gt=0, le=3)


class Probe(BaseModel):
    online: bool
    ms: int


class Readiness(BaseModel):
    status: Literal["ready", "degraded", "unavailable"]
    postgres: Probe
    redis: Probe


async def postgres(settings: Settings) -> None:
    connection = await asyncpg.connect(settings.database_url.get_secret_value())
    try:
        await connection.fetchval("SELECT 1")
    finally:
        await connection.close(timeout=0.2)


async def cache(settings: Settings) -> None:
    async with Redis.from_url(
        settings.redis_url.get_secret_value(), retry=Retry(NoBackoff(), 0)
    ) as client:
        if not await client.ping():
            raise ConnectionError()


async def measure(
    check: Callable[[Settings], Awaitable[None]], settings: Settings
) -> Probe:
    start = perf_counter()
    try:
        async with asyncio.timeout(settings.probe_timeout):
            await check(settings)
        online = True
    except Exception:  # noqa: BLE001 - dependency boundary
        # Never expose connection strings or raw driver exceptions.
        online = False
    return Probe(online=online, ms=round((perf_counter() - start) * 1000))


def routes(settings: Settings) -> APIRouter:
    router = APIRouter(prefix="/health")

    @router.get("/live")
    async def live() -> dict[str, str]:
        return {"status": "alive"}

    @router.get("/ready", responses={503: {"model": Readiness}})
    async def ready(response: Response) -> Readiness:
        db, redis = await asyncio.gather(
            measure(postgres, settings), measure(cache, settings)
        )
        response.headers["Cache-Control"] = "no-store"
        if not db.online or not redis.online:
            response.status_code = 503
        return Readiness(
            status="unavailable"
            if not db.online
            else "ready"
            if redis.online
            else "degraded",
            postgres=db,
            redis=redis,
        )

    return router
