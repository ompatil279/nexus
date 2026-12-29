"""Exercise the production web app with real dependencies."""

import os
import sys
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright

base = "http://127.0.0.1:3000"
state = sys.argv[1]
title, code = {
    "ready": ("All systems operational", 200),
    "degraded": ("Service degraded", 503),
    "offline": ("API unreachable", 502),
}[state]
reply = httpx.get(base + "/api/health", timeout=10, trust_env=False)
assert reply.status_code == code, reply.text
if state != "offline":
    assert reply.json()["status"] == state
    assert reply.json()["postgres"]["online"]
    assert reply.json()["redis"]["online"] == (state == "ready")

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    for size, width, height in [("desktop", 1440, 900), ("mobile", 390, 844)]:
        page = browser.new_page(viewport={"width": width, "height": height})
        page.goto(base + "/status")
        expect(page.locator("h1")).to_have_text(title, timeout=15000)
        page.keyboard.press("Tab")
        expect(page.get_by_role("button", name="Refresh")).to_be_focused()
        with page.expect_response("**/api/health") as result:
            page.keyboard.press("Enter")
        assert result.value.status == code
        expect(page.locator("button")).to_be_enabled(timeout=8000)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.evaluate("document.fonts.ready")
        path = Path(os.getenv("SHOTS", "docs/screenshots")) / f"01-{state}-{size}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(path), full_page=True)
        page.close()
    browser.close()
print(state, "passed")
