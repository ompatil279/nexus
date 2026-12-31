from uuid import uuid4

import pytest
from fastapi import HTTPException

from nexus.vault import filename, path


@pytest.mark.parametrize(
    "bad",
    [
        "../input.pdf",
        "x\\test.pdf",
        "x.html",
        "a.pdf.exe",
        ".pdf",
        "empty",
        "\n.txt",
        "a" * 180 + ".md",
    ],
)
def test_unsupported(bad: str) -> None:
    with pytest.raises(HTTPException):
        filename(bad)


def test_key() -> None:
    w, p, s = uuid4(), uuid4(), uuid4()
    assert path(w, p, s) != path(w, uuid4(), s)
    assert filename("Proposal 2.PDF") == "Proposal 2.PDF"
