"""Hypothetical project scenarios and export."""

import os

from dashboard import account
from durable import setup
from openpyxl import load_workbook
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
            f"{base}/dashboard/{scope['workspace_id']}/projects/{scope['project_id']}/finance"
        )
        page.get_by_text("Save scenario", exact=True).click()
        expect(page.get_by_text("Scenario saved", exact=True)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(
            path=f"docs/screenshots/26-model-{size}.jpg", full_page=True, quality=90
        )
        page.get_by_label("Monthly cost per hire").fill("15000")
        expect(page.get_by_text("No burn", exact=True)).to_be_visible()
        page.get_by_label("Opening cash").fill("-5000")
        expect(page.get_by_text("0.0 months", exact=True)).to_be_visible()
        page.get_by_label("Scenario name").fill("Reduced payroll")
        page.get_by_text("Save scenario", exact=True).click()
        expect(page.get_by_text("Scenario saved", exact=True)).to_be_visible()
        page.reload()
        expect(page.get_by_label("Scenario name")).to_have_value("Reduced payroll")
        rows = client.post("scenarios", json=scope).json()
        assert rows[0]["projection"]["monthly"][-1] == -5000 and len(rows) == 2
        assert (
            account()
            .post("export-scenario", json={**scope, "scenario_id": rows[0]["id"]})
            .status_code
            == 403
        )
        page.get_by_label("Saved scenarios").select_option(rows[1]["id"])
        page.get_by_text("XLSX", exact=True).click()
        with page.expect_popup() as ready:
            page.get_by_text("projection.xlsx", exact=True).click()
        popup = ready.value
        with popup.expect_download() as item:
            popup.get_by_text("Download file").click()
        with item.value.path().open("rb") as f:
            wb = load_workbook(f)
            assert (
                wb["Inputs"]["B10"].value == 50000
                and wb["Cash flow"]["G16"].value == "=B16+F16"
            )
        popup.close()
        page.close()
        print(size, "finance passed")
    browser.close()
