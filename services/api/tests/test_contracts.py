import pytest
from pydantic import ValidationError

from nexus.contracts import Completion, Usage, events


def test_safe_defaults():
    c = Completion(messages=[{"role": "user", "content": "Hello"}])
    assert c.provider == "ollama" and not c.allow_external
    assert Usage().input_tokens is None


@pytest.mark.parametrize(
    "invalid",
    [
        {"max_tokens": 0},
        {"messages": []},
        {"provider": "unknown"},
        {"api_key": "no"},
        {"messages": [{"role": "tool", "content": "x"}]},
    ],
)
def test_reject_invalid(invalid):
    with pytest.raises(ValidationError):
        Completion.model_validate(
            {"messages": [{"role": "user", "content": "a"}], **invalid}
        )


def test_events():
    assert events.validate_json('{"type":"delta","text":"ok"}').type == "delta"
    with pytest.raises(ValidationError):
        events.validate_python({"type": "usage", "input_tokens": -1})
