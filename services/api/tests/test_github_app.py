import asyncio
import json
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException

from nexus import github_app as gh


def test_grants(monkeypatch):
    pid = uuid4()
    monkeypatch.setenv(
        "NEXUS_GITHUB_PROJECTS",
        json.dumps(
            {
                str(pid): {
                    "installation": 17,
                    "repository_id": 8,
                    "repository": "fixture/project",
                }
            }
        ),
    )
    monkeypatch.setattr(gh, "signature", lambda: "app")
    with pytest.raises(HTTPException):
        gh.binding(uuid4())

    def handler(req):
        assert req.url.host == "api.github.com"
        if req.method == "POST":
            assert req.headers["authorization"] == "Bearer app"
            body = json.loads(req.content)
            assert body == {"repository_ids": [8], "permissions": {"contents": "read"}}
            return httpx.Response(
                201, json={"token": "installation", "permissions": body["permissions"]}
            )
        assert req.headers["authorization"] == "Bearer installation"
        if req.url.path.endswith("/branches"):
            return httpx.Response(200, json=[{"name": "main"}])
        if req.url.path.endswith("/project"):
            return httpx.Response(200, json={"id": 8})
        return httpx.Response(401, json={"message": "private diagnostic"})

    async def check():
        g = gh.GitHub(gh.binding(pid), httpx.MockTransport(handler))
        await g.connect()
        assert await g.branches() == ["main"]
        with pytest.raises(HTTPException) as err:
            await g.head("main")
        assert err.value.status_code == 403 and "private" not in err.value.detail

    asyncio.run(check())
