import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    for size, width in [("desktop", 1440), ("mobile", 390), ("narrow", 320)]:
        for delayed in (True, False):
            page = browser.new_page(
                viewport={"width": width, "height": 900}, reduced_motion="reduce"
            )
            if delayed:
                page.route("**/*.js*", lambda route: route.abort())
            page.goto("http://127.0.0.1:3000/", wait_until="networkidle")
            expect(page.locator("h1")).to_be_visible()
            assert (
                page.locator(".core").evaluate("el=>getComputedStyle(el).animationName")
                == "none"
            )
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if not delayed and width > 320:
                page.screenshot(
                    path=str(Path("docs/screenshots") / f"03-home-{size}.jpg"),
                    full_page=True,
                    quality=92,
                )
            page.get_by_text("Explore the demo").click()
            assert page.url.endswith("#preview")
            for name, heading in [
                ("Market research", "Assess an EV charging site"),
                ("Product quality", "Review a sensor validation plan"),
                ("Recruitment", "Plan a hiring pilot"),
            ]:
                page.get_by_text(name, exact=True).click()
                expect(page.get_by_text(heading)).to_be_visible()
                for summary in page.locator("article:visible summary").all():
                    summary.click()
                assert page.locator("article:visible details[open]").count() == 3
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                )
            if not delayed and width == 390:
                page.locator("#preview").screenshot(
                    path="docs/screenshots/03-preview-mobile.jpg", quality=92
                )
            page.get_by_text("System status").click()
            expect(page).to_have_url("http://127.0.0.1:3000/status")
            page.close()
        print(size, "passed")
    browser.close()
