import asyncio
import os

from dashboard import account, seed
from playwright.sync_api import expect, sync_playwright

client = account()
asyncio.run(seed(client.get("session").json()["id"]))
items = {w["name"]: w["id"] for w in client.get("workspaces").json()}
base = "http://127.0.0.1:3000"
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    for width, size in [(1440, "desktop"), (390, "mobile")]:
        page = browser.new_page(viewport={"width": width, "height": 980})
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
        page.goto(base + "/dashboard/" + items["Sample"])
        expect(page.get_by_text("1 / 2", exact=True)).to_be_visible()
        expect(page.locator('[aria-hidden="true"] svg path').first).to_be_attached(
            timeout=10000
        )
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(
            path=f"docs/screenshots/07-sample-{size}.jpg", quality=90, full_page=True
        )
        page.get_by_text("Sample recruitment pilot").click()
        expect(page.get_by_text("2 tasks")).to_be_visible()
        page.get_by_text("Close", exact=True).click()
        page.get_by_label("Active workspace").select_option(value=items["Empty"])
        expect(page.get_by_text("No projects yet")).to_be_visible()
        expect(page.get_by_text("Sample recruitment pilot")).to_have_count(0)
        page.screenshot(
            path=f"docs/screenshots/07-empty-{size}.jpg", quality=90, full_page=True
        )
        page.close()
        print(size, "passed")
    browser.close()
