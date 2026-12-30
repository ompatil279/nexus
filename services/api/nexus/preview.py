import asyncio
from contextlib import aclosing
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .contracts import Completion, Delta, Done, Failure, Message
from .definitions import Definition
from .gateway import Gateway, Models
from .workspaces import Workspace


class Exchange(BaseModel):
    role: Literal["user", "assistant"]
    content: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ]


class Preview(Workspace):
    model_config = ConfigDict(extra="forbid")
    definition: Definition
    messages: list[Exchange] = Field(min_length=1, max_length=7)


async def sandbox(body: Preview) -> dict[str, str]:
    d = body.definition
    if len(body.messages) % 2 == 0 or any(
        m.role != ("user" if i % 2 == 0 else "assistant")
        for i, m in enumerate(body.messages)
    ):
        raise HTTPException(422, "Invalid message order")
    system = f"You are {d.name}, a {d.role}. Focus: {d.specialization}. {d.instructions} Respond in {d.output} as plain text. You have no tools or external access. Never claim to have taken actions."
    request = Completion(
        messages=[
            Message(role="system", content=system),
            *[Message(role=m.role, content=m.content) for m in body.messages],
        ],
        max_tokens=min(128, d.max_tokens),
    )
    gateway = Gateway(Models(ollama_model=d.model))
    text = ""
    try:
        async with (
            asyncio.timeout(min(d.seconds, 90)),
            aclosing(gateway.stream(request)) as events,
        ):
            async for event in events:
                if isinstance(event, Delta):
                    text = (text + event.text)[:4000]
                elif isinstance(event, Done) and text.strip():
                    return {"reply": text}
                elif isinstance(event, Failure):
                    break
    except TimeoutError:
        raise HTTPException(504, "Preview timed out") from None
    raise HTTPException(503, "Local preview unavailable")
