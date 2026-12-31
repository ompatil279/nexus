import json

import pytest

from nexus.grounding import validate


@pytest.mark.parametrize(
    "answer,quote,valid",
    [
        ("Pune", "The pilot starts in Pune.", True),
        ("London", "The pilot starts in Pune.", False),
        ("London", "The pilot starts in London.", False),
        ("Pune in starts", "The pilot starts in Pune.", False),
    ],
)
def test_quote(answer: str, quote: str, valid: bool) -> None:
    result = validate(
        json.dumps({"answer": answer, "support": quote}), "The pilot starts in Pune."
    )
    assert (result == answer) == valid
    assert validate("bad-json", "the source") is None
