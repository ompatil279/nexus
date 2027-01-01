import pytest

from nexus.claims import assess


def sources(*texts):
    return [{"state": "excerpt", "excerpt": t} for t in texts]


def test_exact_offsets_and_conflict():
    pages = sources("Survey. Sales rose 12.5%. Other news.", "Sales rose 15%.")
    r = assess("Sales rose 12.5%", pages)
    assert r["status"] == "conflict" and r["review"]
    assert [e["stance"] for e in r["evidence"]] == ["support", "contradiction"]
    for e in r["evidence"]:
        assert pages[e["index"]]["excerpt"][e["start"] : e["end"]] == e["quote"]


@pytest.mark.parametrize(
    "claim,text,status",
    [
        ("Sales rose 15%.", "Sales rose 12%.", "contradicted"),
        ("Sales rose 15%.", "Costs rose 15%.", "uncertain"),
        ("Sales rose 15%.", "Sales rose 15 million.", "uncertain"),
        ("Sales rose 15%.", "Sales did not rise 15%.", "uncertain"),
        ("Sales rose 15% in 2020.", "Sales rose 15% in 2021.", "uncertain"),
        ("Sales rose 15%.", "Sales rose 15.00%.", "supported"),
        ("Revenue was $1,200.", "Revenue was $1200.", "supported"),
        ("It is profitable.", "It is profitable.", "supported"),
        ("The leader is Atlas.", "Sales rose 15%.", "uncertain"),
    ],
)
def test_matching(claim, text, status):
    result = assess(claim, sources(text))
    assert result["status"] == status
    assert result["review"] == (status != "supported")


def test_unsupported_number():
    result = assess(
        "Revenue rose 98%.", [{"state": "duplicate"}, {"state": "unavailable"}]
    )
    assert result["review"] and result["unsupported_number"] and not result["evidence"]
