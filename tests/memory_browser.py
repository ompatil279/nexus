"""Run with the loopback context-checking model fixture."""

import os

from dashboard import account
from playwright.sync_api import expect, sync_playwright

base = "http://127.0.0.1:3000"
client = account()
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

        page.goto(f"{base}/dashboard/{wid}/projects/{scope['project_id']}")

        panel = page.get_by_role("region", name="Memory controls")
        panel.get_by_role("button", name="Memory", exact=False).first.click()
        expect(panel.get_by_text("No saved notes here.")).to_be_visible()
        note = panel.get_by_role("textbox", name="Note", exact=True)
        note.fill("Use Indian rupees")
        save = panel.get_by_text("Save memory", exact=True)
        expect(save).to_be_disabled()
        consent = panel.get_by_role(
            "checkbox", name="Save this private note", exact=False
        )
        consent.check()
        save.click()
        selected = panel.get_by_role("checkbox", name="Use Indian rupees", exact=False)
        expect(selected).to_be_visible()
        expect(selected).not_to_be_checked()
        selected.check()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        panel.screenshot(path=f"docs/screenshots/19-memory-{size}.jpg", quality=92)
        page.get_by_label("Message", exact=True).fill("Check selected context")
        page.get_by_label("Send message").click()
        expect(
            page.get_by_role("region", name="Conversation").get_by_text(
                "selected", exact=True
            )
        ).to_be_visible()
        expect(selected).not_to_be_checked()
        panel.get_by_text("Correct", exact=True).click()
        expect(consent).not_to_be_checked()
        note.fill("Prefer INR")
        consent.check()
        panel.get_by_text("Save correction").click()
        expect(panel.get_by_text("Prefer INR", exact=True)).to_be_visible()
        panel.get_by_text("Forget", exact=True).click()
        panel.get_by_text("Keep", exact=True).click()
        panel.get_by_text("Forget", exact=True).click()
        panel.get_by_text("Confirm forget").click()
        expect(panel.get_by_text("No saved notes here.")).to_be_visible()
        print(size, "passed")
        page.close()
    browser.close()
