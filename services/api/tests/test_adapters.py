import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from nexus import adapters, data_adapters


@pytest.mark.parametrize(
    "key,domain,field",
    [
        ("github", "api.github.com", "repositories"),
        ("gitlab", "gitlab.com", ""),
        ("gmail", "gmail.googleapis.com", "labels"),
        ("outlook", "graph.microsoft.com", "value"),
        ("slack", "slack.com", "channels"),
        ("teams", "graph.microsoft.com", "value"),
        ("drive", "www.googleapis.com", "files"),
        ("onedrive", "graph.microsoft.com", "value"),
        ("dropbox", "api.dropboxapi.com", "entries"),
        ("notion", "api.notion.com", "results"),
        ("trello", "api.trello.com", ""),
        ("asana", "app.asana.com", "data"),
        ("gcal", "www.googleapis.com", "items"),
        ("ocal", "graph.microsoft.com", "value"),
        ("docs", "www.googleapis.com", "files"),
        ("office", "graph.microsoft.com", "value"),
        ("azure", "management.azure.com", "value"),
        ("gcp", "cloudresourcemanager.googleapis.com", "projects"),
        ("rest", "example.org", ""),
        ("models", "example.org", "data"),
    ],
)
def test_metadata(key, domain, field):
    def handler(request):
        assert request.url.host == domain and request.url.scheme == "https"
        assert "fixture-token" in request.headers[
            "Authorization"
        ] and "fixture-token" not in str(request.url)
        assert request.method == ("POST" if key in ("dropbox", "notion") else "GET")
        data = [{"name": "example.docx"}, {"name": "photo.jpg"}]
        return httpx.Response(200, json={field: data, "ok": True} if field else data)

    config = {"url": "https://example.org/v1", "token": "fixture-token", "key": "app"}
    assert asyncio.run(adapters.fetch(key, config, httpx.MockTransport(handler))) == (
        1 if key == "office" else 2
    )
    with pytest.raises(adapters.Revoked):
        asyncio.run(
            adapters.fetch(
                key, config, httpx.MockTransport(lambda r: httpx.Response(401))
            )
        )


def test_retry():
    with (
        patch.object(adapters, "fetch", side_effect=adapters.Transient) as f,
        pytest.raises(adapters.Transient),
    ):
        asyncio.run(adapters.snapshot("gmail", {}))
    assert f.call_count == 2
    with (
        patch.object(adapters, "fetch", side_effect=adapters.Revoked) as f,
        pytest.raises(adapters.Revoked),
    ):
        asyncio.run(adapters.snapshot("gmail", {}))
    assert f.call_count == 1


def test_storage():
    with patch.object(data_adapters.boto3, "client") as factory:
        factory.return_value.list_buckets.return_value = {"Buckets": [{}]}
        assert asyncio.run(
            adapters.snapshot("aws", {"access": "fixture", "secret": "fixture"})
        ) == (1, 1)
        factory.return_value.close.assert_called_once()


def test_mongo():
    with patch.object(data_adapters, "AsyncMongoClient") as factory:
        mongo = factory.return_value
        mongo.close = AsyncMock()
        mongo.get_default_database.return_value.list_collection_names = AsyncMock(
            return_value=["demo"]
        )
        assert asyncio.run(adapters.snapshot("mongo", {"dsn": "fixture"})) == (1, 1)
        mongo.close.assert_awaited_once()


def test_mysql():
    conn = MagicMock()
    cursor = AsyncMock()
    cursor.fetchone.return_value = (2,)
    conn.cursor.return_value.__aenter__.return_value = cursor
    with patch.object(data_adapters.aiomysql, "connect", AsyncMock(return_value=conn)):
        assert asyncio.run(
            adapters.snapshot(
                "mysql",
                {
                    "host": "fixture",
                    "user": "user",
                    "password": "demo",
                    "database": "db",
                },
            )
        ) == (2, 1)
        conn.close.assert_called_once()
