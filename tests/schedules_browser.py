"""Test a real schedule without dispatching any public action."""

import os

from durable import setup
from playwright.sync_api import expect, sync_playwright

base = "http://127.0.0.1:3000"
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    for width, size in [(1440, "desktop"), (390, "mobile")]:
        client, scope, _ = setup()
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
            f"{base}/dashboard/{scope['workspace_id']}/projects/{scope['project_id']}/workflow"
        )
        panel = page.get_by_role("region", name="Scheduled automation")
        panel.get_by_text("Schedules", exact=True).click()
        panel.get_by_text("Preview starts", exact=True).click()
        expect(panel.get_by_text("Next three starts")).to_be_visible()
        expect(panel.get_by_text("00:00", exact=False)).to_have_count(3)
        panel.get_by_label("Time zone").fill("Bad/Zone")
        expect(panel.get_by_text("Next three starts")).to_have_count(0)
        panel.get_by_text("Preview starts").click()
        expect(panel.get_by_text("Check your time zone", exact=False)).to_be_visible()
        panel.get_by_label("Time zone").fill("Asia/Kolkata")
        panel.get_by_label("Missed runs").select_option("once")
        panel.get_by_text("Preview starts").click()
        panel.get_by_text("Create schedule").click()
        panel.get_by_text("Pause", exact=True).click()
        expect(panel.get_by_text("Paused", exact=True)).to_be_visible()
        page.reload()
        panel.get_by_text("Schedules", exact=True).click()
        panel.get_by_text("Resume", exact=True).click()
        expect(panel.get_by_text("Active", exact=True)).to_be_visible()
        panel.get_by_text("Preview starts").click()
        expect(panel.get_by_text("Next three starts")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(
            path=f"docs/screenshots/24-schedule-{size}.jpg", full_page=True, quality=92
        )
        panel.get_by_text("Pause", exact=True).click()
        expect(panel.get_by_text("Paused", exact=True)).to_be_visible()
        page.close()
        print(size, "schedule passed")
    browser.close()
