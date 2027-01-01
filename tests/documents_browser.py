"""Rich editor and revision persistence on two viewports."""

import os

from dashboard import account
from durable import setup
from playwright.sync_api import expect, sync_playwright

base = "http://127.0.0.1:3000"
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    for width, size in [(1440, "desktop"), (390, "mobile")]:
        client, scope, _ = setup()
        client.post("sample-research", json=scope).raise_for_status()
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
            f"{base}/dashboard/{scope['workspace_id']}/projects/{scope['project_id']}/documents"
        )
        page.get_by_label("Document title").fill("Competitive review")
        body = page.get_by_label("Document body")
        body.click()
        page.get_by_text("Section", exact=True).click()
        expect(body).to_be_focused()
        page.keyboard.type("Pricing strategy")
        page.keyboard.press("Enter")
        page.keyboard.type("Check list prices against signed quotes before approval.")
        page.keyboard.press("Enter")
        page.get_by_text("Cite Atlas", exact=False).click()
        expect(body).to_be_focused()
        page.keyboard.press("Control+End")
        page.get_by_text("Table", exact=True).click()
        expect(body).to_be_focused()
        expect(body.locator("table")).to_have_count(1)
        for i, label in enumerate(
            [
                "Product",
                "Price",
                "Review",
                "Atlas",
                "$12",
                "Pending",
                "Beacon",
                "$15",
                "Pending",
            ]
        ):
            body.locator("th,td").nth(i).click()
            page.keyboard.type(label)
        page.get_by_text("Save revision", exact=True).click()
        expect(page.get_by_text("Saved v1", exact=True)).to_be_visible()
        page.get_by_text("PDF", exact=True).click()
        with page.expect_popup() as ready:
            page.get_by_text("report-v1.pdf", exact=True).click()
        popup = ready.value
        with popup.expect_download() as output:
            popup.get_by_text("Download file").click()
        assert output.value.path().read_bytes().startswith(b"%PDF")
        popup.close()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(
            path=f"docs/screenshots/25-editor-{size}.jpg", full_page=True, quality=92
        )
        page.get_by_label("Document title").fill("Price review")
        page.get_by_text("Save revision", exact=True).click()
        expect(page.get_by_text("Saved v2", exact=True)).to_be_visible()
        page.reload()
        page.get_by_label("Open document").select_option(label="Price review")
        expect(body.locator("h2")).to_contain_text("Pricing strategy")
        expect(body.locator("td").first).to_contain_text("Atlas")
        expect(body.locator("blockquote")).to_contain_text("Sample")
        page.get_by_text("v1 · Competitive review", exact=False).click()
        expect(page.get_by_label("Document title")).to_have_value("Competitive review")
        page.get_by_text("Save revision", exact=True).click()
        expect(page.get_by_text("Saved v3", exact=True)).to_be_visible()
        doc = {
            **scope,
            "document_id": client.post("documents", json=scope).json()["items"][0][
                "document_id"
            ],
        }
        rows = client.post("document", json=doc).json()
        assert len(rows) == 3 and rows[2]["content"] == rows[0]["content"]
        assert account().post("document", json=doc).status_code == 403
        assert client.post("save-document", json={**doc, **rows[1]}).status_code == 409
        print(size, "editor passed")
        page.close()
    browser.close()
