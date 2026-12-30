from uuid import uuid4

import pytest
from pydantic import ValidationError

from nexus.handoffs import Handoff


def test_message():
    sender = uuid4()
    fields = {
        "workspace_id": uuid4(),
        "project_id": uuid4(),
        "run_id": uuid4(),
        "sequence": 1,
        "correlation_id": uuid4(),
        "sender": sender,
        "recipient": uuid4(),
    }
    m = Handoff.model_validate(fields)
    assert Handoff.model_validate_json(m.model_dump_json()) == m
    for change in [
        {"recipient": sender},
        {"sequence": 0},
        {"sequence": True},
        {"artifact_id": "bad"},
        {"raw_prompt": "forbidden"},
    ]:
        with pytest.raises(ValidationError):
            Handoff.model_validate(fields | change)
