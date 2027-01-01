"""Hypothetical project scenarios and export."""

import os

from deck_api import sample
from playwright.sync_api import expect, sync_playwright
from pptx import Presentation

base = "http://127.0.0.1:3000"
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    for width, size in [(1440, "desktop"), (390, "mobile")]:
        client, scope = sample()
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
            f"{base}/dashboard/{scope['workspace_id']}/projects/{scope['project_id']}/decks"
        )
        page.get_by_label("Saved projection").select_option(scope["scenario_id"])
        page.get_by_label("Notebook excerpt").select_option(f"{scope['notebook_id']}/0")
        save = page.get_by_text("Save approved outline", exact=True)
        expect(save).to_be_disabled()
        agree = page.get_by_role("checkbox")
        agree.check()
        expect(save).to_be_enabled()
        page.get_by_label("Brand", exact=True).fill("Northwind")
        expect(agree).not_to_be_checked()
        page.get_by_text("03 · Cash flow").click()
        page.get_by_label("Slide title").fill("Projected monthly cash")
        notes = "Show the hiring assumptions before discussing runway."
        page.get_by_label("Speaker notes").fill(notes)
        agree.check()
        save.click()
        expect(page.get_by_text("Approved outline saved.")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(
            path=f"docs/screenshots/28-deck-{size}.jpg", full_page=True, quality=90
        )
        page.get_by_text("PPTX", exact=True).click()
        with page.expect_popup() as ready:
            page.get_by_text("investor-brief.pptx", exact=True).click()
        popup = ready.value
        with popup.expect_download() as item:
            popup.get_by_text("Download file").click()
        with item.value.path().open("rb") as f:
            parsed = Presentation(f)
            assert parsed.slides[2].notes_slide.notes_text_frame.text == notes
            assert any(s.has_chart for s in parsed.slides[2].shapes)
        popup.close()
        page.context.close()
    browser.close()
print("Deck approval and editable browser downloads passed")
