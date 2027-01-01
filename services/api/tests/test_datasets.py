import base64
from io import BytesIO
from uuid import uuid4

import pytest
from openpyxl import Workbook

from nexus.datasets import Upload, profile, read


def upload(data, fmt="csv"):
    return Upload(
        format=fmt,
        payload=base64.b64encode(data).decode(),
        workspace_id=uuid4(),
        project_id=uuid4(),
    )


def test_formats():
    wb = Workbook()
    for row in (["team", "cost"], ["A", 2], ["B", None], ["A", 2]):
        wb.active.append(row)
    out = BytesIO()
    wb.save(out)
    csv = read(upload(b"team,cost\nA,2\nB,\nA,2"))[1]
    assert csv == read(upload(out.getvalue(), "xlsx"))[1]
    result = profile(csv)
    assert result["duplicates"] == 1
    assert result["columns"][1]["missing"] == 1
    assert result["columns"][1]["median"] == 2
    assert result["columns"][0]["top"][0] == ("A", 2)
    wb.active["B4"] = "=5+5"
    bad = BytesIO()
    wb.save(bad)
    with pytest.raises(ValueError):
        read(upload(bad.getvalue(), "xlsx"))


@pytest.mark.parametrize(
    "content", [b"id,id\n1,2", b"\xff\n2", b"col\n1,3", b"a,b\n", b"a\n" + b"x" * 501]
)
def test_invalid(content):
    with pytest.raises(ValueError):
        read(upload(content))
