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
        scope = {"workspace_id": wid}
        pid = client.post(
            "new-project", json={**scope, "name": "Recruitment platform"}
        ).json()["id"]
        scope["project_id"] = pid
        page.goto(f"{base}/dashboard/{wid}/projects/{pid}")
        page.get_by_label("Project goal").fill(
            "Build a recruitment startup proposal with market research, competitors, financial projections, branding, a landing page and investor presentation."
        )
        page.get_by_text("Generate plan", exact=True).click()
        expect(page.locator("details")).to_have_count(7)
        page.locator("summary").first.click()
        dep = page.locator("details").first.get_by_label("T07")
        dep.check()
        save = page.get_by_text("Save plan", exact=True)
        accept = page.get_by_text("Accept plan", exact=True)
        save.click()
        expect(page.get_by_text("Dependency cycle", exact=False)).to_be_visible()
        dep.uncheck()
        save.click()
        expect(accept).to_be_enabled()
        accept.click()
        expect(page.get_by_text("v1 · Accepted")).to_be_visible()
        page.reload()
        expect(page.get_by_text("v1 · Accepted")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(
            path=f"docs/screenshots/13-plan-{size}.jpg", quality=90, full_page=True
        )
        page.locator("summary").first.click()
        page.locator("details").first.get_by_label("Task title").fill(
            "Market sizing and demand"
        )
        expect(accept).to_be_disabled()
        save.click()
        expect(page.get_by_text("v2 · Awaiting acceptance")).to_be_visible()
        assert (
            client.post("accept-plan", json={**scope, "revision": 1}).status_code == 409
        )
        assert account().post("plan", json=scope).status_code == 403
        print(size, "passed")
        page.close()
    browser.close()
