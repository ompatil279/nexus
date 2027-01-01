"""Branch editing and round-trip in a real browser."""

import json
import os

from dashboard import account
from playwright.sync_api import expect, sync_playwright

base = "http://127.0.0.1:3000"
client = account()
# Browser interactions can outlast the API server idle connection timeout.
client.headers["Connection"] = "close"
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

        page.goto(f"{base}/dashboard/{wid}/projects/{scope['project_id']}/workflow")

        page.on("pageerror", lambda exc: print(str(exc)[:120]))
        page.get_by_text("Load example").click()

        def saved(i, page=page):
            expect(page.get_by_text(f"Saved · v{i}", exact=True)).to_be_visible(
                timeout=9000
            )

        saved(1)
        expect(page.locator(".react-flow__edge")).to_have_count(3)
        page.locator(".react-flow__node").filter(has_text="Condition").click()
        expect(page.get_by_label("Instructions")).to_have_value("Enough evidence?")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.evaluate("scrollTo(0,0)")
        page.wait_for_timeout(500)
        page.screenshot(
            path=f"docs/screenshots/22-builder-{size}.jpg", quality=92, full_page=True
        )
        page.get_by_label("Connect to").select_option("1")
        expect(page.get_by_text("Invalid workflow", exact=False)).to_be_visible()
        with page.expect_download() as download:
            page.get_by_text("Export", exact=True).click()
        data = download.value.path().read_bytes()
        graph = json.loads(data)
        assert len(graph["edges"]) == 3

        def upload(content, page=page):
            page.get_by_label("Import workflow").set_input_files(
                {"name": "flow.json", "mimeType": "application/json", "buffer": content}
            )

        upload(b'{"version":2}')
        expect(page.get_by_text("Invalid workflow", exact=False)).to_be_visible()
        saved(1)
        page.get_by_text("Delete node").click()
        saved(2)
        expect(page.locator(".react-flow__node")).to_have_count(3)
        page.get_by_text("Undo", exact=True).click()
        saved(3)
        page.get_by_label("Restore revision").select_option("2")
        saved(4)
        upload(data)
        saved(5)
        page.reload()
        saved(5)
        assert client.post("workflow", json=scope).json()["graph"] == graph
        page.get_by_label("Search nodes").fill("Test execution")
        page.get_by_role("button", name="Test execution").click()
        saved(6)
        page.get_by_label("Instructions").fill("Run checks")
        saved(7)
        page.get_by_label("Connect to").select_option("3")
        saved(8)
        expect(page.locator(".react-flow__edge")).to_have_count(4)
        page.get_by_role("button", name="Zoom In", exact=False).first.click(
            timeout=3000
        )
        print(size, "workflow passed")
        page.close()
    browser.close()
