"""Drive the real worker with the CI model fixture on a disposable database."""

import os
import subprocess
import sys

from dashboard import account
from playwright.sync_api import expect, sync_playwright

base = "http://127.0.0.1:3000"
client = account()
wid = client.post("create", json={"name": "Operations"}).json()["id"]
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    for width, size in [(1440, "desktop"), (390, "mobile")]:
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
        scope = {"workspace_id": wid}
        scope["project_id"] = client.post(
            "new-project", json={**scope, "name": "Recruitment strategy"}
        ).json()["id"]
        plan = client.post(
            "generate-plan",
            json={
                **scope,
                "goal": "Startup financial model and competitor analysis",
                "method": "rules",
            },
        ).json()
        plan["budget"] = 500
        client.post(
            "save-plan", json={**scope, "revision": 0, "plan": plan}
        ).raise_for_status()
        client.post("accept-plan", json={**scope, "revision": 1}).raise_for_status()
        page.goto(f"{base}/dashboard/{wid}/projects/{scope['project_id']}")
        panel = page.get_by_role("region", name="Mission Control")
        launch = panel.get_by_text("Run plan v1")
        launch.click()
        panel.get_by_text("Cancel run").click()
        expect(panel.get_by_text("Synced · cancelled")).to_be_visible()
        launch.click()
        expect(panel.get_by_text("Live · queued")).to_be_visible()
        worker = subprocess.Popen(
            [sys.executable, "-m", "nexus.worker"], cwd="services/api"
        )
        try:
            expect(panel.get_by_text("1/5 complete", exact=False)).to_be_visible(
                timeout=30000
            )
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            if size == "mobile":
                panel.get_by_text("List view").click()
            panel.screenshot(path=f"docs/screenshots/16-live-{size}.jpg", quality=92)
            if size == "mobile":
                panel.get_by_text("Graph view").click()
            panel.get_by_role("button", name="T02", exact=False).click()
            expect(panel.get_by_label("Filter timeline")).to_have_value("T02")
            panel.get_by_label("Filter timeline").select_option("")
            expect(panel.get_by_text("Synced · completed")).to_be_visible(timeout=60000)
            expect(panel.get_by_text("5/5 complete", exact=False)).to_be_visible()
            panel.get_by_text("View report").click()
            expect(panel.locator("pre")).not_to_be_empty()
            page.reload()
            expect(panel.get_by_text("Synced · completed")).to_be_visible()
            expect(panel.get_by_label("Run timeline").locator("li")).to_have_count(17)
            print(size, "passed")
        finally:
            worker.terminate()
            worker.wait()
            page.close()
    browser.close()
