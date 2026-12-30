import os

from dashboard import account
from playwright.sync_api import expect, sync_playwright

base = "http://127.0.0.1:3000"
client = account()
wid = client.post("create", json={"name": "Studio"}).json()["id"]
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
        page.goto(f"{base}/dashboard/{wid}")
        page.get_by_text("New project", exact=True).click()
        page.get_by_label("Project name").fill("Research notes")
        page.get_by_text("Create project", exact=True).click()
        page.get_by_label("Message", exact=True).fill(
            "Write 50 short lines about cities."
        )
        page.get_by_label("Local model").select_option(index=0)
        page.get_by_label("Send message").click()
        expect(page.get_by_text("streaming", exact=True)).to_be_visible()
        page.wait_for_timeout(450)
        if size == "desktop":
            page.reload()
            expect(
                page.get_by_role("region", name="Conversation").locator("article")
            ).to_have_count(1)
        if page.get_by_text("Stop", exact=True).is_visible():
            page.get_by_text("Stop", exact=True).click()
        expect(page.get_by_text("Retry reply")).to_be_visible(timeout=15000)
        page.reload()
        expect(page.get_by_text("Retry reply")).to_be_visible()
        page.get_by_text("Retry reply").click()
        expect(page.get_by_text("streaming", exact=True)).to_be_visible()
        expect(page.get_by_text("streaming", exact=True)).to_have_count(
            0, timeout=125000
        )
        expect(
            page.get_by_role("region", name="Conversation").locator("article")
        ).to_have_count(1)
        expect(page.get_by_text("Retry reply")).to_have_count(0)
        if not os.getenv("LIVE_CHAT"):
            expect(page.locator("pre code")).to_contain_text("print(1)")
            expect(page.locator("article img")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(
            path=f"docs/screenshots/10-chat-{size}.jpg", quality=92, full_page=True
        )
        page.close()
        print(size, "passed")
    browser.close()
