from io import BytesIO

import pytest
from openpyxl import load_workbook

from nexus.finance import Assumptions, forecast, workbook


def inputs(**change):
    return Assumptions(
        **(
            {
                "name": "Case",
                "opening": 120000,
                "receipts": 50000,
                "fixed": 40000,
                "hires": 2,
                "salary": 10000,
            }
            | change
        )
    )


def test_math():
    base = forecast(inputs())
    assert base["runway"] == 12 and base["monthly"][-1] == 0
    assert base["sensitivity"] == [48000, 24000, 0, -24000, -48000]
    assert forecast(inputs(salary=15000))["monthly"][-1] == -120000
    assert forecast(inputs(salary=5000))["runway"] is None
    assert forecast(inputs(opening=-1))["runway"] == 0


@pytest.mark.parametrize("name", ["=2+2", " +SUM(A1)", "-1", "@ref"])
def test_untrusted_text(name):
    book = load_workbook(BytesIO(workbook(inputs(name=name))))
    assert book["Inputs"]["B5"].data_type == "s"
    assert book["Cash flow"]["B6"].value == "=G5"
    assert len(book["Sensitivity"]._charts) == 1
    assert len(book["Cash flow"]._charts) == 1


def test_bad_assumption():
    with pytest.raises(ValueError):
        inputs(salary="=1")
