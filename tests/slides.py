"""Render every slide. Check native chart values against recalculated workbook ranges."""

import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import load_workbook
from pptx import Presentation
from pypdf import PdfReader

from nexus.decks import Outline
from nexus.finance import Assumptions, workbook
from nexus.presentation import build

a = Assumptions(
    name="Illustrative base case",
    opening=1200000,
    receipts=250000,
    fixed=220000,
    hires=2,
    salary=50000,
)
outline = Outline(
    brand="NORTHWIND",
    accent="#6942D0",
    titles=[
        "Investment outlook",
        "Competitive pricing",
        "Projected monthly cash",
        "Hiring cost sensitivity",
    ],
    notes=[
        "Review assumptions.",
        "Check the original quote.",
        "Figures are projections.",
        "Cost per hire varies.",
    ],
)
source = {
    "sample": True,
    "title": "Atlas",
    "excerpt": "The sample plan starts at $12 per user per month. Confirm pricing against a signed offer before approval.",
    "checked": "2027-01-01",
}
with TemporaryDirectory() as temp:
    root = Path(temp)
    out = Path(os.getenv("SLIDE_CHECK", root / "rendered"))
    out.mkdir(parents=True, exist_ok=True)
    deck = root / "brief.pptx"
    deck.write_bytes(build(outline, source, a))
    model = root / "projection.xlsx"
    model.write_bytes(workbook(a))
    for path, fmt in [(deck, "pdf"), (model, "xlsx")]:
        subprocess.run(
            [
                "soffice",
                "-env:UserInstallation=" + (root / "profile").as_uri(),
                "--headless",
                "--convert-to",
                fmt,
                "--outdir",
                str(out),
                str(path),
            ],
            check=True,
            timeout=180,
        )
    pdf = PdfReader(out / "brief.pdf")
    assert len(pdf.pages) == 4
    parsed = Presentation(deck)
    book = load_workbook(out / "projection.xlsx", data_only=True)
    for i, slide in enumerate(parsed.slides):
        text = " ".join(pdf.pages[i].extract_text().split())
        assert outline.titles[i] in text and "NORTHWIND" in text
        assert slide.notes_slide.notes_text_frame.text == outline.notes[i]
        if i >= 2:
            chart = next(s.chart for s in slide.shapes if s.has_chart)
            data = (
                book["Cash flow"]["G5:G16"] if i == 2 else book["Sensitivity"]["C5:C9"]
            )
            assert list(chart.series[0].values) == [r[0].value for r in data]
            assert chart.plots[0].has_data_labels
    print("Four rendered slides, notes and 17 workbook values passed")
