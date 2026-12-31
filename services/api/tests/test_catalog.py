import asyncio
import json
from uuid import uuid4

import httpx
import pytest

from nexus.catalog import Feed, available, snapshot
from nexus.workspaces import Project


def test_project_catalog(monkeypatch: pytest.MonkeyPatch) -> None:
    scope = Project(workspace_id=uuid4(), project_id=uuid4())
    monkeypatch.setenv(
        "VAULT_FEEDS",
        json.dumps(
            [
                {
                    **scope.model_dump(mode="json"),
                    "label": "news",
                    "location": "https://example.org/news",
                    "kind": "website",
                }
            ]
        ),
    )
    assert available(scope)[0].label == "news"
    assert not available(Project(workspace_id=scope.workspace_id, project_id=uuid4()))


def test_page_and_redirect() -> None:
    feed = Feed(
        workspace_id=uuid4(),
        project_id=uuid4(),
        kind="website",
        label="report",
        location="https://example.org/",
    )

    def content(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, content=b"<head>hidden</head><p>Report</p><script>ignored</script>"
        )

    assert asyncio.run(snapshot(feed, httpx.MockTransport(content))) == b"Report"
    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(
            snapshot(
                feed,
                httpx.MockTransport(
                    lambda req: httpx.Response(
                        302, headers={"Location": "https://example.net/"}
                    )
                ),
            )
        )


def test_github_revision() -> None:
    url = "https://raw.githubusercontent.com/owner/repo/"
    for ref in ["main", "a" * 40]:
        feed = Feed(
            workspace_id=uuid4(),
            project_id=uuid4(),
            kind="github",
            label="manual",
            location=url + ref + "/README.md",
        )
        task = snapshot(
            feed,
            httpx.MockTransport(lambda req: httpx.Response(200, content=b"# Manual")),
        )
        if ref == "main":
            with pytest.raises(ValueError):
                asyncio.run(task)
        else:
            assert asyncio.run(task) == b"# Manual"
