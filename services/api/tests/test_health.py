import asyncio

import pytest
from fastapi.testclient import TestClient

from nexus import health
from nexus.main import create_app


@pytest.mark.parametrize(
    "pg,redis,status,code",
    [
        (True, True, "ready", 200),
        (True, False, "degraded", 503),
        (False, True, "unavailable", 503),
        (False, False, "unavailable", 503),
    ],
)
def test_readiness(monkeypatch, pg, redis, status, code):
    monkeypatch.setenv("DATABASE_URL", "private")
    monkeypatch.setenv("REDIS_URL", "private")
    monkeypatch.setenv("PROBE_TIMEOUT", "0.05")

    async def database(_):
        if not pg:
            raise RuntimeError("private")

    async def cache(_):
        if not redis:
            await asyncio.sleep(2)

    monkeypatch.setattr(health, "postgres", database)
    monkeypatch.setattr(health, "cache", cache)
    client = TestClient(create_app())
    assert client.get("/health/live").json() == {"status": "alive"}
    result = client.get("/health/ready")
    assert result.status_code == code
    assert "private" not in result.text
    assert result.json()["status"] == status
    assert result.json()["redis"]["online"] == redis
    assert result.json()["postgres"]["online"] == pg
