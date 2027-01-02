"""Real API, PostgreSQL and Monaco. Only GitHub transport and signing are fixtures."""

import base64
import json
import os
from unittest.mock import patch

import httpx
from dashboard import account, headers
from durable import setup
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

from nexus import github_app, publications
from nexus.main import create_app

base = "http://127.0.0.1:3000"


class Fixture:
    def __init__(self):
        self.head = "a" * 40
        self.writes = []
        self.revoked = False

    def serve(self, request):
        path = request.url.path
        body = json.loads(request.content) if request.content else {}

        def ok(data):
            return httpx.Response(200, json=data)

        if path == "/app/installations/12/access_tokens":
            if self.revoked:
                return httpx.Response(401)
            assert body["repository_ids"] == [1234]
            if body["permissions"]["contents"] == "write":
                assert body["permissions"] == {
                    "contents": "write",
                    "pull_requests": "write",
                }
            return ok({"token": "fake", "permissions": body["permissions"]})
        root = "/repos/fixture/recruitment"
        assert path.startswith(root)
        tail = path[len(root) :]
        if request.method == "GET":
            if not tail:
                return ok({"id": 1234})
            if tail == "/branches":
                return ok([{"name": "main"}, {"name": "develop"}])
            if tail == "/git/ref/heads/develop":
                return ok({"ref": "refs/heads/develop", "object": {"sha": self.head}})
            if tail == "/git/trees/" + "b" * 40:
                return ok({"tree": [{"path": "src", "type": "tree", "sha": "1" * 40}]})
            if tail == "/git/trees/" + "1" * 40:
                return ok(
                    {
                        "tree": [
                            {
                                "path": "pricing.py",
                                "type": "blob",
                                "size": 42,
                                "mode": self.mode,
                                "sha": "2" * 40,
                            }
                        ]
                    }
                )
            if tail == "/git/blobs/" + "2" * 40:
                return ok(
                    {
                        "encoding": "base64",
                        "content": base64.b64encode(
                            b"def quote(seats):\n    return seats * 12\n"
                        ).decode(),
                    }
                )
            if tail == "/git/commits/" + self.head:
                return ok({"tree": {"sha": "b" * 40}})
        assert request.method == "POST"
        self.writes.append(tail)
        if tail == "/git/trees":
            assert (
                body["tree"][0]["content"] == SOURCE
                and body["tree"][0]["mode"] == "100755"
            )
            return ok({"sha": "c" * 40})
        if tail == "/git/commits":
            assert body["parents"] == [self.head]
            return ok({"sha": "d" * 40})
        if tail == "/git/refs":
            assert (
                body["ref"].startswith("refs/heads/nexus/") and body["sha"] == "d" * 40
            )
            return ok({})
        assert tail == "/pulls" and body["base"] == "develop"
        return ok({"number": 17, "id": 891})


SOURCE = """def quote(seats):
    if seats < 1:
        raise ValueError("Choose at least one seat")

    rate = 10 if seats >= 20 else 12
    return seats * rate
"""


def scenario(browser, width, size):
    client, scope, _ = setup()
    f = {**scope, "path": "src/pricing.py"}
    client.post("code-create", json=f).raise_for_status()
    draft = {**f, "revision": 1, "token": None, "source": SOURCE, "action": "draft"}
    token = client.post("code-change", json=draft).raise_for_status().json()["token"]
    client.post(
        "code-change", json={**draft, "token": token, "action": "approve"}
    ).raise_for_status()
    fake = Fixture()
    os.environ["NEXUS_GITHUB_PROJECTS"] = json.dumps(
        {
            scope["project_id"]: {
                "repository": "fixture/recruitment",
                "repository_id": 1234,
                "installation": 12,
            }
        }
    )
    page = browser.new_page(viewport={"width": width, "height": 960})
    page.context.add_cookies(
        [
            {
                "name": "nexus_local",
                "value": client.cookies["nexus_local"],
                "url": base,
                "httpOnly": True,
            }
        ]
    )
    with (
        patch.object(github_app, "signature", return_value="fixture"),
        patch.object(
            publications,
            "GitHub",
            side_effect=lambda repo: github_app.GitHub(
                repo, httpx.MockTransport(fake.serve)
            ),
        ),
        TestClient(create_app(), headers=headers, cookies=dict(client.cookies)) as api,
    ):

        def post(action, body):
            return api.post("/auth/github-" + action, json=body)

        fake.revoked = True
        assert post("branches", scope).status_code == 403
        fake.revoked = False
        for mode in ["120000", "160000"]:
            fake.mode = mode
            assert post("preview", {**f, "base": "develop"}).status_code == 422
        fake.mode = "100755"

        def preview():
            return (
                post("preview", {**f, "base": "develop"})
                .raise_for_status()
                .json()["id"]
            )

        approval = {**scope, "preview_id": preview(), "approved": True}
        assert post("publish", {**approval, "approved": False}).status_code == 422
        assert (
            account().post("github-preview", json={**f, "base": "develop"}).status_code
            == 403
        )
        fake.head = "e" * 40
        assert post("publish", approval).status_code == 409 and not fake.writes
        other = preview()
        sent = []

        def proxy(route):
            action = route.request.url.split("github-")[-1]
            data = route.request.post_data_json
            if action == "publish":
                sent.append(data)
            response = post(action, data)
            route.fulfill(status=response.status_code, json=response.json())

        page.route("**/api/auth/github-*", proxy)
        page.goto(
            f"{base}/dashboard/{scope['workspace_id']}/projects/{scope['project_id']}/github"
        )
        page.get_by_label("Base branch").select_option("develop")
        page.get_by_text("Preview diff").click()
        submit = page.get_by_text("Create commit and PR", exact=True)
        expect(submit).to_be_disabled()
        page.locator(".monaco-diff-editor .line-insert").first.wait_for(
            state="attached", timeout=12000
        )
        page.get_by_role("checkbox").check()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(
            path=f"docs/screenshots/31-github-{size}.jpg", full_page=True, quality=90
        )
        submit.click()
        expect(page.get_by_text("PR #17 opened")).to_be_visible()
        assert post("publish", sent[0]).status_code == 409
        assert post("publish", {**approval, "preview_id": other}).status_code == 409
        assert fake.writes == ["/git/trees", "/git/commits", "/git/refs", "/pulls"]
    page.context.close()


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    scenario(browser, 1440, "desktop")
    scenario(browser, 390, "mobile")
    browser.close()
print(
    "Fixture GitHub grant, revocation, stale base, approval, branch and duplicate checks passed"
)
