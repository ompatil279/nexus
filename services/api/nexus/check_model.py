"""Explicit opt-in local test. Does not contact hosted providers."""

import asyncio
from contextlib import aclosing

from .contracts import Completion, Delta, Done, Failure, Message, Usage
from .gateway import Gateway, Models


async def check() -> None:
    gateway = Gateway(Models())
    request = Completion(
        messages=[Message(role="user", content="Count from one to twenty in English.")],
        max_tokens=24,
    )
    result = [event async for event in gateway.stream(request)]
    assert isinstance(result[-1], Done), result[-1]
    assert any(isinstance(event, Delta) for event in result)
    assert isinstance(result[-2], Usage) and result[-2].output_tokens
    print(result[-2])
    cancel = asyncio.Event()
    async with aclosing(gateway.stream(request, cancel)) as stream:
        assert isinstance(await anext(stream), Delta)
        cancel.set()
        assert await anext(stream) == Failure(code="cancelled")
    print("Local stream interrupted and closed")


if __name__ == "__main__":
    asyncio.run(check())
