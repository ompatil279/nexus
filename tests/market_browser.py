"""Package approval, rollback, stale clients and rating replacement."""

import os

from package_api import sample
from playwright.sync_api import expect, sync_playwright

base = "http://127.0.0.1:3000"


def scenario(browser, width, size):
    c, w, p = sample()
    c.headers["Connection"] = "close"
    page = browser.new_page(viewport={"width": width, "height": 960})
    page.set_default_timeout(10000)
    page.context.add_cookies(
        [
            {
                "name": "nexus_local",
                "value": c.cookies["nexus_local"],
                "url": base,
                "httpOnly": True,
            }
        ]
    )
    page.goto(f"{base}/dashboard/{w['workspace_id']}/market")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click()

    page.get_by_label("document.read").check()
    click("Publish v1")
    expect(page.get_by_text("Published privately.")).to_be_visible()
    click("Publish package")
    for label in ["document.read", "source.search", "Project memory"]:
        page.get_by_label(label).check()
    click("Publish v2")
    version = page.get_by_label("Review version")
    version.select_option("1")
    expect(page.get_by_text("Install v1")).to_be_disabled()
    page.get_by_role("checkbox").check()
    click("Install v1")
    expect(page.get_by_text("Installed v1 · Agent revision 1")).to_be_visible()
    click("Rate 4 stars")
    expect(page.get_by_text("4 (1)")).to_be_visible()
    click("Rate 5 stars")
    expect(page.get_by_text("5 (1)")).to_be_visible()
    search = page.get_by_label("Search packages")
    search.fill("missing")
    expect(page.get_by_text("No matching packages")).to_be_visible()
    search.fill("Research")
    version.select_option("2")
    expect(page.get_by_text("· Added")).to_have_count(2)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.screenshot(
        path=f"docs/screenshots/33-market-{size}.jpg", full_page=True, quality=90
    )
    click("Decline")
    expect(version).to_have_value("1")
    assert len(c.post("market", json=w).json()["installs"]) == 1
    attempted = {
        **w,
        "role": p["role"],
        "version": 2,
        "approved": True,
        "expected_revision": 1,
        "permissions": ["document.read"],
    }
    assert c.post("package-install", json=attempted).status_code == 422
    version.select_option("2")
    page.get_by_role("checkbox").check()
    click("Install v2")
    expect(page.get_by_text("Installed v2 · Agent revision 2")).to_be_visible()
    version.select_option("1")
    page.get_by_role("checkbox").check()
    click("Restore v1")
    expect(page.get_by_text("Installed v1 · Agent revision 3")).to_be_visible()
    attempted["permissions"] = ["document.read", "memory.project", "source.search"]
    assert c.post("package-install", json=attempted).status_code == 409
    agent = c.post("agents", json=w).json()["agents"][0]
    history = c.post("revisions", json={**w, "agent_id": agent["agent_id"]}).json()
    assert len(history) == 3 and history[0]["definition"] == history[2]["definition"]
    assert (
        history[1]["definition"]["memory"] == "project"
        and history[0]["definition"]["memory"] == "none"
    )
    page.context.close()


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    scenario(browser, 1440, "desktop")
    scenario(browser, 390, "mobile")
    browser.close()
print(
    "Pinned install, ratings, expanded permission refusal, stale approval and rollback passed"
)
