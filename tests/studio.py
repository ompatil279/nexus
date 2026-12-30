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
        page.goto(f"{base}/dashboard/{wid}/studio")

        def click(label, page=page):
            page.get_by_role("button", name=label, exact=True).click()

        expect(page.get_by_label("Role template")).to_have_value("Research Analyst")
        click("Clone")
        name = page.get_by_label("Agent name")
        expect(name).to_have_value("Research Analyst copy")
        name.fill(f"Orion {size}")
        seconds = page.get_by_label("Time (seconds)")
        seconds.fill("920")
        expect(page.get_by_role("button", name="Publish")).to_be_disabled()
        seconds.fill("90")
        click("Save draft")
        expect(page.get_by_text("Private draft saved")).to_be_visible()
        page.reload()
        click("Resume saved draft")
        expect(name).to_have_value(f"Orion {size}")
        page.get_by_label("Preview message").fill(
            "Give two tips for checking a source."
        )
        click("Test agent")
        transcript = page.get_by_role("region", name="Preview transcript")
        expect(transcript.locator("p")).to_have_count(2, timeout=100000)
        assert transcript.locator("p").last.inner_text().strip() != f"Orion {size}"
        assert not transcript.locator("img,script").count()
        click("Publish")
        expect(page.get_by_text("Published revision 1")).to_be_visible()
        page.screenshot(
            path=f"docs/screenshots/12-preview-{size}.jpg", quality=90, full_page=True
        )
        seconds.fill("35")
        expect(transcript.locator("p")).to_have_count(0)
        click("Publish")
        expect(page.get_by_text("Published revision 2")).to_be_visible()
        click("Restore v1")
        expect(seconds).to_have_value("90")
        click("Publish")
        expect(page.get_by_text("Published revision 3")).to_be_visible()
        expect(page.get_by_text("v3 · 90s")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(
            path=f"docs/screenshots/12-studio-{size}.jpg", quality=90, full_page=True
        )
        print(size, "passed")
        page.close()
    browser.close()
