"""Exercise batch upload with a dedicated test bucket after vault_api.py."""

import os
import subprocess
import sys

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
        panel = page.get_by_role("region", name="Knowledge Vault")
        expect(panel.get_by_text("No sources yet.")).to_be_visible()
        worker = subprocess.Popen(
            [sys.executable, "-m", "nexus.ingest"], cwd="services/api"
        )
        try:
            source = {
                "name": "Hiring brief.md",
                "mimeType": "text/markdown",
                "buffer": b"The recruitment pilot launches in Pune on 14 July.",
            }
            other = {
                "name": "Demand.csv",
                "mimeType": "text/csv",
                "buffer": b"Month,Leads\nApril,50",
            }
            bad = {
                "name": "Scan.pdf",
                "mimeType": "application/pdf",
                "buffer": b"%PDF-broken",
            }
            panel.get_by_label("Choose documents").set_input_files(
                [source, source, other, bad]
            )
            expect(
                panel.get_by_text("3 queued · 1 duplicate", exact=False)
            ).to_be_visible(timeout=20000)
            expect(panel.get_by_text("ready", exact=True)).to_have_count(
                2, timeout=25000
            )
            expect(panel.get_by_text("failed", exact=True)).to_be_visible(timeout=10000)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            question = panel.get_by_label("Ask your sources")
            question.fill("Where does the recruitment pilot launch?")
            panel.get_by_text("Find evidence").click()
            expect(panel.locator("blockquote")).to_contain_text("Pune", timeout=60000)
            panel.locator("summary").first.click()
            expect(panel.get_by_text("Character 1", exact=False)).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            panel.screenshot(
                path=f"docs/screenshots/18-evidence-{size}.jpg", quality=92
            )
            assert (
                account()
                .post(
                    "ask-vault",
                    json={
                        **scope,
                        "question": "Where does the recruitment pilot launch?",
                    },
                )
                .status_code
                == 403
            )
            panel.get_by_label("Select a short quote", exact=False).check()
            panel.get_by_text("Find evidence").click()
            expect(
                panel.get_by_text(
                    "Local model selection"
                    if os.getenv("LIVE_QUOTE")
                    else "No verified selection",
                    exact=False,
                )
            ).to_be_visible(timeout=45000)
            expect(panel.locator("blockquote")).to_contain_text("Pune")
            panel.screenshot(path=f"docs/screenshots/18-quote-{size}.jpg", quality=92)
            question.fill("Who won the tennis tournament?")
            panel.get_by_text("Find evidence").click()
            expect(
                panel.get_by_text("No supporting passage", exact=False)
            ).to_be_visible(timeout=15000)
            expect(panel.locator("blockquote")).to_have_count(0)
            panel.screenshot(path=f"docs/screenshots/18-abstain-{size}.jpg", quality=92)
            remove = panel.get_by_label("Delete Scan.pdf v1")
            remove.click()
            panel.get_by_text("Keep").click()
            remove.click()
            panel.get_by_text("Delete version").click()
            expect(panel.get_by_text("Scan.pdf")).to_have_count(0, timeout=10000)
            page.reload()
            expect(panel.locator("li")).to_have_count(2)
            print(size, "passed")
        finally:
            worker.terminate()
            worker.wait()
            page.close()
    browser.close()
