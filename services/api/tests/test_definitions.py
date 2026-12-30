import pytest
from pydantic import ValidationError

from nexus.definitions import ROLES, Definition, catalogue


def test_templates():
    presets = catalogue()
    assert len(presets) == len({p.instructions for p in presets}) == 36
    assert {p.role for p in presets} == set(ROLES)
    assert len({r.group for r in ROLES.values()}) == 5
    assert "source.search" in ROLES["Research Analyst"].tools


@pytest.mark.parametrize(
    "patch",
    [
        {"role": "root"},
        {"tools": ["shell"]},
        {"tools": ["source.search"]},
        {"tools": ["task.read"] * 2},
        {"seconds": 0},
        {"seconds": 901},
        {"budget_cents": -1},
        {"budget_cents": True},
        {"max_tokens": 2049},
        {"approval": "never"},
        {"memory": "global"},
        {"model": "unknown:cloud"},
        {"instructions": " "},
        {"secret": "unsafe"},
    ],
)
def test_policy(patch):
    with pytest.raises(ValidationError):
        Definition.model_validate(catalogue()[0].model_dump() | patch)
