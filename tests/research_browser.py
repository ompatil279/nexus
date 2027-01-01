"""Exercise sample research and plan approval with no external traffic."""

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

        panel = page.get_by_role("region", name="Research notebook")
        panel.get_by_text("New comparison").click()
        titles = panel.get_by_label("Article titles", exact=False)
        titles.fill("PostgreSQL\nMySQL\nMySQL")
        panel.get_by_label("Focus").fill("License")
        panel.get_by_text("Review sources").click()
        expect(
            panel.get_by_text("https://en.wikipedia.org/wiki/MySQL", exact=True)
        ).to_have_count(1)
        expect(panel.get_by_text("Approve and collect")).to_be_visible()
        titles.fill("Changed")
        expect(panel.get_by_text("Approve and collect")).to_have_count(0)
        panel.get_by_text("Close form").click()
        body = {**scope, "subjects": ["Atlas", "Beacon"], "focus": "pricing"}
        assert client.post("research", json=body).status_code == 422
        assert client.post("notebooks", json=scope).json() == []
        panel.get_by_text("Save sample comparison").click()
        expect(panel.get_by_text("2 excerpts from 4 pages")).to_be_visible()
        page.reload()
        expect(panel.get_by_text("Same content as Atlas.")).to_be_visible()
        expect(panel.get_by_text("Could not read this page.")).to_be_visible()
        expect(panel.get_by_text("Sample data")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        panel.screenshot(path=f"docs/screenshots/20-notebook-{size}.jpg", quality=92)
        assert account().post("notebooks", json=scope).status_code == 403
        assert len(client.post("notebooks", json=scope).json()) == 1
        page.close()
        print(size, "research passed")
    browser.close()
