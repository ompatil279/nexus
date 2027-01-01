"""Recalculate actual edited formulas with an independent spreadsheet engine."""

import subprocess
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import load_workbook

from nexus.finance import Assumptions, workbook

a = Assumptions(
    name="Verification",
    opening=120000,
    receipts=50000,
    fixed=40000,
    hires=2,
    salary=10000,
)
cases = [
    (120000, 10000, 12, 0),
    (120000, 15000, 6, -120000),
    (120000, 5000, "No burn", 120000),
    (-10000, 10000, 0, -130000),
]
with TemporaryDirectory() as tmp:
    root = Path(tmp)
    out = root / "recalculated"
    out.mkdir()
    for i, (opening, cost, _, _) in enumerate(cases):
        b = load_workbook(BytesIO(workbook(a)))
        b["Inputs"]["B6"] = opening
        b["Inputs"]["B10"] = cost
        b.save(root / f"case{i}.xlsx")
    subprocess.run(
        [
            "soffice",
            "-env:UserInstallation=" + (root / "profile").as_uri(),
            "--headless",
            "--convert-to",
            "xlsx",
            "--outdir",
            str(out),
            *map(str, root.glob("*.xlsx")),
        ],
        check=True,
        timeout=240,
    )
    for i, (_, _, months, closing) in enumerate(cases):
        b = load_workbook(out / f"case{i}.xlsx", data_only=True)
        assert b["Inputs"]["B12"].value == months
        assert b["Cash flow"]["G16"].value == closing
        assert b["Sensitivity"]["C7"].value == closing
        if i == 0:
            assert (
                b["Sensitivity"]["C5"].value == 48000
                and b["Sensitivity"]["C9"].value == -48000
            )
    print("Four edited workbooks recalculated and reconciled")
