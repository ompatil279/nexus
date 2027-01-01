"""Run approved revisions on a separate worker."""

import os
import subprocess
import sys
from uuid import uuid4

from dashboard import account
from durable import setup
from playwright.sync_api import expect, sync_playwright

base = "http://127.0.0.1:3000"
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    for width, size in [(1440, "desktop"), (390, "mobile")]:
        client, scope, _ = setup()
        client.headers["Connection"] = "close"
        file = {**scope, "path": "tests/test_balance.py"}
        client.post("code-create", json=file).raise_for_status()
        draft = {
            **file,
            "source": """import unittest

class BalanceTest(unittest.TestCase):
    def test_closing_cash(self):
        self.assertEqual(1200000 + 12 * (250000 - 320000), 360000)

unittest.main()
""",
            "revision": 1,
            "token": None,
            "action": "draft",
        }
        token = (
            client.post("code-change", json=draft).raise_for_status().json()["token"]
        )
        client.post(
            "code-change", json={**draft, "token": token, "action": "approve"}
        ).raise_for_status()
        body = {**file, "revision": 2, "approved": True, "request_id": str(uuid4())}
        assert account().post("run-code", json=body).status_code == 403
        assert (
            client.post("run-code", json={**body, "approved": False}).status_code == 422
        )
        assert client.post("run-code", json={**body, "revision": 1}).status_code == 409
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
        page.goto(
            f"{base}/dashboard/{scope['workspace_id']}/projects/{scope['project_id']}/code"
        )

        button = page.get_by_text("Run approved revision", exact=True)
        expect(button).to_be_disabled()
        page.get_by_role("checkbox").check()
        with page.expect_response("**/auth/run-code") as resp:
            button.click()
        assert resp.value.ok
        approval = resp.value.request.post_data_json
        assert client.post("run-code", json=body).status_code == 429
        worker = subprocess.Popen([sys.executable, "-m", "nexus.job_worker"])
        try:
            if os.getenv("NEXUS_PYTHON_IMAGE"):
                expect(page.get_by_text("passed · exit 0")).to_be_visible(timeout=25000)
                expect(page.get_by_text("Ran 1 test", exact=False)).to_be_visible()
            else:
                expect(page.get_by_text("Isolation unavailable")).to_be_visible(
                    timeout=8000
                )
            assert client.post("run-code", json=approval).status_code == 409
            assert len(client.post("code-results", json=file).json()) == 1
            expect(page.locator(".monaco-editor").first).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.screenshot(
                path=f"docs/screenshots/30-sandbox-{size}.jpg",
                quality=90,
                full_page=True,
            )
        finally:
            worker.terminate()
            worker.wait(timeout=5)
        page.context.close()
    browser.close()
print(
    "Explicit revision approval, concurrency cap, worker result and replay denial passed"
)
