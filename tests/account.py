import os
import secrets

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    for size, width in [("desktop", 1440), ("mobile", 390)]:
        page = browser.new_page(viewport={"width": width, "height": 900})
        page.goto("http://127.0.0.1:3000")
        page.get_by_text("Get started").click()
        email = f"test-{secrets.token_hex(5)}@example.org"
        password = secrets.token_hex(15)

        def credentials(secret, page=page, email=email):
            page.get_by_label("Email").fill(email)
            page.get_by_label("Password").fill(secret)

        def capture(name, page=page, size=size):
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.screenshot(
                path=f"docs/screenshots/04-{name}-{size}.jpg",
                quality=90,
                full_page=True,
            )

        expect(page.get_by_text("Create an account")).to_be_visible()
        capture("signup")
        credentials(password)
        page.get_by_role("button", name="Create account").click()
        expect(page.get_by_label("Display name")).to_be_visible(timeout=12000)
        assert "nexus_local" not in page.evaluate("document.cookie")
        page.get_by_label("Display name").fill("Alex Rivera")
        page.get_by_label("Primary focus").select_option("engineering")
        capture("setup")
        page.get_by_text("Save profile").click()
        expect(page.get_by_text("Alex Rivera")).to_be_visible()
        page.reload()
        expect(page.get_by_text("engineering")).to_be_visible()
        page.get_by_text("Edit profile").click()
        page.get_by_label("Display name").fill("Alex R.")
        page.get_by_text("Save profile").click()
        expect(page.get_by_text("Alex R.")).to_be_visible()
        page.get_by_text("Sign out").click()
        credentials(password)
        page.get_by_role("button", name="Create account").click()
        expect(page.locator("form").get_by_role("alert")).to_contain_text(
            "Account unavailable"
        )
        page.get_by_text("Already registered? Sign in").click()
        credentials(secrets.token_hex(13))
        page.get_by_role("button", name="Sign in", exact=True).click()
        expect(page.locator("form").get_by_role("alert")).to_contain_text(
            "Invalid email or password"
        )
        credentials(password)
        page.get_by_role("button", name="Sign in", exact=True).click()
        expect(page.get_by_text("Alex R.")).to_be_visible()
        print(size, "passed")
        page.close()
    browser.close()
