import os
import secrets

from playwright.sync_api import expect, sync_playwright

base = "http://127.0.0.1:3000"


def signup(page):
    email = secrets.token_hex(8) + "@example.org"
    res = page.request.post(
        base + "/api/auth/signup",
        headers={"origin": base, "x-nexus-request": "1"},
        data={"email": email, "password": secrets.token_hex(20)},
    )
    assert res.status == 201
    page.goto(base + "/workspaces")
    expect(page.get_by_text("Create your first workspace")).to_be_visible()
    return email


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    for width, size in [(1440, "desktop"), (390, "mobile")]:
        page = browser.new_page(viewport={"width": width, "height": 950})
        signup(page)
        guest = browser.new_page()
        email = signup(guest)
        page.get_by_label("Organization name").fill("Meridian Studio")
        page.get_by_text("Create organization").click()
        page.get_by_label("Workspace name").fill("Product research")
        page.get_by_text("Create workspace", exact=True).click()
        expect(page.locator("select option:checked").first).to_have_text(
            "Meridian Studio / Product research"
        )
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(
            path=f"docs/screenshots/05-workspaces-{size}.jpg",
            quality=90,
            full_page=True,
        )
        page.get_by_label("Invite email").fill(email)
        page.get_by_text("Create invitation").click()
        token = page.locator("code").inner_text()
        page.get_by_label("Active workspace").select_option(
            label="Meridian Studio / General"
        )
        expect(page.locator("code")).to_have_count(0)
        guest.get_by_label("Invitation code").fill(token)
        guest.get_by_text("Join organization").click()
        expect(guest.get_by_text("Organization members", exact=True)).to_be_visible()
        expect(guest.get_by_text("Create invitation")).to_have_count(0)
        page.reload()
        expect(page.get_by_text("New member · member")).to_be_visible()
        print(size, "passed")
        page.close()
        guest.close()
    browser.close()
