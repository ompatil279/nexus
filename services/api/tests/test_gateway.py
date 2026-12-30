import asyncio

import httpx
import pytest

from nexus.contracts import Completion
from nexus.gateway import Gateway, Models


def collect(provider="hosted", approved=True, key="fixture", response=None):
    async def run():
        def handle(req):
            assert response is not None
            if provider == "hosted":
                assert req.headers["Authorization"] == "Bearer fixture"
            if isinstance(response, Exception):
                raise response
            return response

        gateway = Gateway(Models(hosted_key=key), httpx.MockTransport(handle))
        request = Completion.model_validate(
            {
                "messages": [{"role": "user", "content": "test"}],
                "provider": provider,
                "allow_external": approved,
            }
        )
        return [item.model_dump() async for item in gateway.stream(request)]

    return asyncio.run(run())


def test_approval_and_missing_key():
    assert collect(approved=False)[0]["code"] == "approval_required"
    assert collect(key=None)[0]["code"] == "missing_credentials"


@pytest.mark.parametrize(
    "response,code",
    [
        (httpx.Response(429), "rate_limit"),
        (httpx.Response(500, text="secret"), "unavailable"),
        (httpx.ReadTimeout("secret"), "timeout"),
        (httpx.Response(200, text="invalid"), "invalid_response"),
        (httpx.Response(200, text=""), "invalid_response"),
    ],
)
def test_redaction(response, code):
    assert collect(response=response) == [{"type": "error", "code": code}]


def test_sse():
    fixture = 'data: {"choices":[{"delta":{"content":"ok"}}]}\n\ndata: {"choices":[],"usage":{"prompt_tokens":5,"completion_tokens":1}}\n\ndata: [DONE]\n'
    result = collect(response=httpx.Response(200, text=fixture))
    assert [r["type"] for r in result] == ["delta", "usage", "done"]
    assert result[1]["input_tokens"] == 5


def test_local_usage():
    fixture = '{"message":{"content":"yes"},"done":true,"eval_count":1,"done_reason":"length"}'
    result = collect(provider="ollama", response=httpx.Response(200, text=fixture))
    assert result[1]["output_tokens"] == 1
    assert result[2]["reason"] == "length"


def test_capabilities():
    local, hosted = Gateway(Models(hosted_key=None)).capabilities()
    assert local.local and local.stream
    assert not hosted.configured
