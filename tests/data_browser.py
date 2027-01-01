"""Train, repeat and verify scoped history from browser uploads."""

import os
from io import BytesIO

from dashboard import account
from durable import setup
from openpyxl import Workbook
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
            f"{base}/dashboard/{scope['workspace_id']}/projects/{scope['project_id']}/data"
        )
        client.headers["Connection"] = "close"
        rows = [["Volume", "Cost", "Team", "Duration"]] + [
            [i, "" if i % 10 == 0 else i * 9, ["East", "West"][i % 2], 3 * i + 2]
            for i in range(50)
        ]
        if size == "mobile":
            wb = Workbook()
            for r in rows:
                wb.active.append(r)
            f = BytesIO()
            wb.save(f)
            data = f.getvalue()
            suffix = "xlsx"
        else:
            data = "\n".join(",".join(map(str, row)) for row in rows).encode()
            suffix = "csv"
        picker = page.get_by_label("Explore a dataset")
        picker.set_input_files(
            {
                "name": "sample." + suffix,
                "mimeType": "application/octet-stream",
                "buffer": data,
            }
        )
        expect(page.get_by_text("50 rows", exact=False)).to_be_visible()
        expect(page.get_by_text("5 missing", exact=False)).to_be_visible()
        page.get_by_label("Target", exact=True).select_option("Duration")
        page.get_by_role("checkbox", name="Volume").check()
        page.get_by_role("checkbox", name="Cost").check()
        for k in (1, 2):
            page.get_by_text("Evaluate model", exact=True).click()
            expect(
                page.get_by_text("40 training · 10 held out", exact=False)
            ).to_have_count(k, timeout=60000)
            if k == 1:
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                page.screenshot(
                    path=f"docs/screenshots/27-data-{size}.jpg",
                    quality=90,
                    full_page=True,
                )
        runs = client.post("evaluations", json=scope).json()
        assert runs[0]["result"]["score"] == runs[1]["result"]["score"]
        assert runs[0]["result"]["run"] != runs[1]["result"]["run"]
        assert account().post("evaluations", json=scope).status_code == 403
        page.reload()
        expect(
            page.get_by_text("40 training · 10 held out", exact=False)
        ).to_have_count(2)
        print(size, "data passed")
        page.close()
    browser.close()
