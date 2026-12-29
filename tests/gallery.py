import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def check(page, state):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), state
    issues = page.evaluate("""async () => (await axe.run(document, {
        runOnly: {type:'tag',values:['wcag2a','wcag2aa','wcag21aa']}
    })).violations.map(v=>[v.id,v.nodes.map(n=>n.target)])""")
    assert not issues, (state, issues)


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    for size, width in [("desktop", 1440), ("mobile", 390), ("narrow", 320)]:
        page = browser.new_page(
            viewport={"width": width, "height": 900}, reduced_motion="reduce"
        )
        page.goto("http://127.0.0.1:3000/gallery", wait_until="networkidle")
        page.add_script_tag(path="apps/web/node_modules/axe-core/axe.min.js")
        check(page, "default")
        path = Path("docs/screenshots")
        if width != 320:
            page.screenshot(path=str(path / f"02-gallery-{size}.png"), full_page=True)
        key = page.keyboard.press
        key("Tab")
        expect(page.get_by_text("Preview loading")).to_be_focused()
        key("Enter")
        expect(page.get_by_text("Loading tasks…")).to_be_visible()
        assert (
            page.locator(".animate-pulse").first.evaluate(
                "el=>getComputedStyle(el).animationName"
            )
            == "none"
        )
        check(page, "loading")
        key("Enter")
        key("Tab")
        expect(page.get_by_text("Adjust view")).to_be_focused()
        key("Enter")
        expect(page.get_by_role("dialog")).to_be_visible()
        expect(page.get_by_role("button", name="Comfortable")).to_be_focused()
        check(page, "dialog")
        if width == 390:
            page.screenshot(path=str(path / "02-dialog-mobile.png"))
        key("Escape")
        expect(page.get_by_text("Adjust view")).to_be_focused()
        key("Enter")
        expect(page.get_by_role("dialog")).to_be_visible()
        key("Tab")
        key("Enter")
        expect(page.get_by_text("Compact view")).to_be_visible()
        check(page, "compact")
        page.close()
        print(size, "passed")
    browser.close()
