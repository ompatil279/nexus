"""Approval controls use an actual worker, local Temporal and the model fixture."""

import os

from durable import setup, worker
from playwright.sync_api import expect, sync_playwright

proc = worker()
base = "http://127.0.0.1:3000"
try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        for width, size in [(1440, "desktop"), (390, "mobile")]:
            client, scope, _ = setup()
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
                f"{base}/dashboard/{scope['workspace_id']}/projects/{scope['project_id']}/workflow"
            )
            panel = page.get_by_role("region", name="Execution history")
            panel.get_by_text("Run saved version").click()
            expect(panel.get_by_text("Approval needed")).to_be_visible(timeout=60000)
            expect(panel.locator("pre")).to_contain_text("Fixture")
            assert panel.locator("img").count() == 0
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.screenshot(
                path=f"docs/screenshots/23-review-{size}.jpg",
                full_page=True,
                quality=90,
            )
            if size == "desktop":
                panel.get_by_text("Reject", exact=True).click()
                expect(panel.get_by_text("rejected", exact=True)).to_be_visible(
                    timeout=30000
                )
                assert panel.get_by_text("Download text").count() == 0
            else:
                panel.get_by_text("Approve", exact=True).click()
                expect(panel.get_by_text("completed", exact=True)).to_be_visible(
                    timeout=30000
                )
                panel.locator("summary").click()
                with page.expect_download() as item:
                    panel.get_by_text("Download text").click()
                assert "Fixture" in item.value.path().read_text()
            page.close()
            print(size, "review passed")
        browser.close()
finally:
    proc.terminate()
    proc.wait()
