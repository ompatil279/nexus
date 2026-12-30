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

        if width == 1440:
            page.get_by_label("Collapse sidebar").click()
            expect(page.get_by_label("Expand sidebar")).to_be_visible()
            page.get_by_label("Expand sidebar").click()
            expect(page.get_by_text("Manage team")).to_be_visible()
        else:
            page.get_by_label("Open navigation").click()
            expect(page.get_by_role("dialog")).to_be_visible()
            page.screenshot(path="docs/screenshots/08-drawer-mobile.jpg", quality=90)
            page.keyboard.press("Escape")
            expect(page.get_by_label("Open navigation")).to_be_focused()
        page.keyboard.press("Control+k")
        search = page.get_by_label("Project name")
        search.fill("no match 123")
        expect(page.get_by_text("No matching projects")).to_be_visible()
        search.fill("recruit")
        target = page.get_by_role("dialog").get_by_role(
            "link", name="Sample recruitment pilot"
        )
        expect(target).to_be_visible()
        page.screenshot(path=f"docs/screenshots/08-search-{size}.jpg", quality=90)
        search.press("Tab")
        expect(target).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.get_by_text("Run history")).to_be_visible()
        page.reload()
        expect(page.get_by_text("2 tasks")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=f"docs/screenshots/08-project-{size}.jpg", quality=90)
        stranger = account()
        page.context.add_cookies(
            [
                {
                    "name": "nexus_local",
                    "value": stranger.cookies["nexus_local"],
                    "url": base,
                    "httpOnly": True,
                }
            ]
        )
        page.reload()
        expect(page.get_by_text("Project unavailable")).to_be_visible()
        expect(page.get_by_text("Sample recruitment pilot")).to_have_count(0)
        page.close()
        print(size, "passed")
    browser.close()
