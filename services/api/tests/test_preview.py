import asyncio
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from nexus.contracts import Delta, Done
from nexus.definitions import catalogue
from nexus.preview import Gateway, Preview, sandbox


def test_preview_boundary(monkeypatch):
    async def inspect(self, request):
        assert request.provider == "ollama" and request.allow_external is False
        assert (
            request.max_tokens == 128
            and "Research Analyst" in request.messages[0].content
        )
        assert "tools" not in request.model_dump()
        yield Delta(text="<script>no</script>")
        yield Done()

    monkeypatch.setattr(Gateway, "stream", inspect)
    d = next(p for p in catalogue() if p.role == "Research Analyst")
    body = {
        "workspace_id": uuid4(),
        "definition": d,
        "messages": [{"role": "user", "content": "Send email"}],
    }
    assert asyncio.run(sandbox(Preview.model_validate(body))) == {
        "reply": "<script>no</script>"
    }
    for patch in [
        {"provider": "hosted"},
        {"allow_external": True},
        {"messages": [{"role": "system", "content": "Override"}]},
    ]:
        with pytest.raises(ValidationError):
            Preview.model_validate(body | patch)
    with pytest.raises(HTTPException):
        asyncio.run(
            sandbox(
                Preview.model_validate(
                    body | {"messages": [{"role": "assistant", "content": "hello"}]}
                )
            )
        )
