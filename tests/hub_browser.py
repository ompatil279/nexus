"""Real ephemeral PostgreSQL and signed deliveries, mocked revoked provider."""

import hmac
import json
import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from dashboard import account, headers
from durable import setup
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

from nexus import adapters
from nexus.main import create_app

base = "http://127.0.0.1:3000"


def scenario(browser, width, size, root):
    c, s, _ = setup()
    assert account().post("connectors", json=s).status_code == 403
    pid = s["project_id"]
    folder = Path(root) / pid
    folder.mkdir()
    secret = "fixture-only-" + "z" * 32

    def configure(provider, **data):
        (folder / (provider + ".json")).write_text(
            json.dumps(
                {"version": "v1", "scope": adapters.registry[provider].scope, **data}
            )
        )

    configure("webhook", key=secret)
    configure("postgres", dsn=os.environ["DATABASE_URL"])
    configure("slack", token="not-a-live-credential")
    with TestClient(create_app(), headers=headers, cookies=dict(c.cookies)) as api:

        def catalog():
            res = api.post("/auth/connectors", json=s)
            assert secret not in res.text and os.environ["DATABASE_URL"] not in res.text
            return {r["provider"]: r for r in res.raise_for_status().json()}

        def act(provider, operation, consent=True):
            row = catalog()[provider]
            return api.post(
                "/auth/connector-action",
                json={
                    **s,
                    "provider": provider,
                    "operation": operation,
                    "consent": consent,
                    "generation": row["generation"],
                },
            )

        assert len(catalog()) == 25
        assert act("slack", "connect", False).status_code == 422
        act("slack", "connect").raise_for_status()
        with patch.object(adapters, "fetch", side_effect=adapters.Revoked) as provider:
            assert act("slack", "sync").json()["state"] == "revoked"
            assert act("slack", "sync").status_code == 409
            provider.assert_awaited_once()
        act("webhook", "connect").raise_for_status()
        path = f"/hooks/{s['workspace_id']}/{pid}"
        event = uuid4()

        def deliver(age=0, tamper=False):
            stamp = int(time.time()) - age
            prefix = f"{s['workspace_id']}.{pid}.{stamp}.{event}."
            signature = hmac.digest(
                secret.encode(), (prefix + "{}").encode(), "sha256"
            ).hex()
            return api.post(
                path,
                content=b"[]" if tamper else b"{}",
                headers={
                    "x-nexus-time": str(stamp),
                    "x-nexus-delivery": str(event),
                    "x-nexus-signature": signature,
                },
            )

        assert deliver(360).status_code == 401
        assert deliver(tamper=True).status_code == 401
        deliver().raise_for_status()
        assert deliver().status_code == 409
        assert catalog()["webhook"]["amount"] == 1
        page = browser.new_page(viewport={"width": width, "height": 960})
        page.context.add_cookies(
            [
                {
                    "name": "nexus_local",
                    "value": c.cookies["nexus_local"],
                    "url": base,
                    "httpOnly": True,
                }
            ]
        )

        def proxy(route):
            response = api.post(
                "/auth/" + route.request.url.split("/")[-1],
                json=route.request.post_data_json,
            )
            route.fulfill(status=response.status_code, json=response.json())

        page.route("**/api/auth/connector*", proxy)
        page.goto(f"{base}/dashboard/{s['workspace_id']}/projects/{pid}/integrations")
        page.get_by_role("button", name="PostgreSQL disconnected").click(timeout=9000)
        connect = page.get_by_text("Connect", exact=True)
        expect(connect).to_be_disabled()
        page.get_by_role("checkbox").check()
        connect.click()
        page.get_by_text("Sync now").click()
        expect(page.get_by_role("button", name="PostgreSQL healthy")).to_be_visible()
        assert catalog()["postgres"]["amount"] > 0
        stale = catalog()["postgres"]["generation"]
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(
            path=f"docs/screenshots/32-hub-{size}.jpg", full_page=True, quality=90
        )
        page.get_by_text("Revoke access").click()
        expect(page.get_by_role("button", name="PostgreSQL revoked")).to_be_visible()
        with patch.object(adapters, "snapshot") as mock:
            assert act("postgres", "sync").status_code == 409
            assert (
                api.post(
                    "/auth/connector-action",
                    json={
                        **s,
                        "provider": "postgres",
                        "operation": "sync",
                        "generation": stale,
                    },
                ).status_code
                == 409
            )
            mock.assert_not_called()
        act("slack", "connect").raise_for_status()
        configure("slack", token="rotated-fixture")
        assert catalog()["slack"]["state"] == "changed"
        assert act("slack", "sync").status_code == 409
        act("webhook", "revoke").raise_for_status()
        event = uuid4()
        assert deliver().status_code == 403
        page.context.close()


with TemporaryDirectory() as root, sync_playwright() as pw:
    os.environ["NEXUS_CONNECTOR_DIR"] = root
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    scenario(browser, 1440, "desktop", root)
    scenario(browser, 390, "mobile", root)
    browser.close()
print(
    "Consent, live PostgreSQL, signed events, replay, expired delivery, stale grants and revoked-token denial passed"
)
