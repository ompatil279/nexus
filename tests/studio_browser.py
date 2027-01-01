"""Monaco project boundary and review lifecycle."""

import os

from durable import setup
from playwright.sync_api import expect, sync_playwright

base = "http://127.0.0.1:3000"
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    for width, size in [(1440, "desktop"), (390, "mobile")]:
        client, scope, _ = setup()
        client.headers["Connection"] = "close"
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
            f"{base}/dashboard/{scope['workspace_id']}/projects/{scope['project_id']}/code"
        )
        page.set_default_timeout(10000)
        page.on("pageerror", lambda err: print("Browser error", err))

        def click(label, page=page):
            page.get_by_role("button", name=label, exact=True).click()

        def add(name, page=page):
            page.get_by_label("New path").fill(name)
            click("Add")
            expect(page.get_by_role("navigation").get_by_text(name)).to_be_visible()

        def enter(value, page=page):
            page.locator(".monaco-editor .view-lines").first.click(
                position={"x": 10, "y": 10}
            )
            page.keyboard.press("Control+a")
            page.context.grant_permissions(["clipboard-read", "clipboard-write"])
            page.evaluate("(s)=>navigator.clipboard.writeText(s)", value)
            page.keyboard.press("Control+v")

        add("README.md")
        page.get_by_placeholder("Describe a change").fill("Print 42")
        click("Suggest patch")
        expect(page.get_by_text("v1 · Private draft saved")).to_be_visible(
            timeout=12000
        )
        click("Reject")
        expect(page.get_by_text("v1 · Approved file")).to_be_visible()
        add("src/runway.py")
        code = """from decimal import Decimal


def runway(cash: Decimal, burn: Decimal) -> Decimal:
    \"\"\"Estimate months of available cash.\"\"\"
    return cash / burn
"""
        enter(code)
        page.reload()
        expect(page.get_by_text("v1 · Private draft saved")).to_be_visible(
            timeout=12000
        )
        click("Review patch")
        click("Approve patch")
        expect(page.get_by_text("v2 · Approved file")).to_be_visible()
        enter(
            code.replace(
                "    return",
                "    if burn <= 0:\n        return Decimal('Infinity')\n    return",
            )
        )
        expect(page.get_by_text("v2 · Private draft saved")).to_be_visible()
        search = page.get_by_label("Search files and code")
        search.fill("Infinity")
        expect(page.locator("aside").get_by_text("README.md")).to_have_count(0)
        search.fill("")
        page.locator("aside").get_by_text("README.md").click()
        page.get_by_role("navigation").get_by_text("src/runway.py").click()
        click("Review patch")
        expect(page.locator(".monaco-diff-editor").first).to_be_visible()
        page.locator(".monaco-diff-editor .line-insert").first.wait_for(
            state="attached"
        )
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(
            path=f"docs/screenshots/29-studio-{size}.jpg", full_page=True, quality=90
        )
        click("Reject")
        expect(page.get_by_text("v2 · Approved file")).to_be_visible()
        click("History")
        page.get_by_label("Compare revision").select_option("1")
        click("Restore as draft")
        expect(page.get_by_text("v2 · Private draft saved")).to_be_visible()
        click("Review patch")
        click("Reject")
        expect(page.get_by_text("v2 · Approved file")).to_be_visible()
        row = client.post(
            "code-history", json={**scope, "path": "src/runway.py"}
        ).json()
        assert len(row) == 2 and row[0]["source"] == code, (row, code)
        page.context.close()
    browser.close()
print("Monaco recovery, tabs, search, approval, diff, rejection and restore passed")
