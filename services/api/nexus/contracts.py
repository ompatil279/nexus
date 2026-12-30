"""Public, provider-neutral chat events. Never expose raw provider errors."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant", "system"]
    content: str = Field(min_length=1, max_length=16000)


class Completion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    messages: list[Message] = Field(min_length=1, max_length=40)
    provider: Literal["ollama", "hosted"] = "ollama"
    allow_external: bool = False
    max_tokens: int = Field(default=256, ge=1, le=2048)
    output_schema: dict[str, object] | None = None


class Capabilities(BaseModel):
    provider: Literal["ollama", "hosted"]
    model: str
    local: bool
    configured: bool
    stream: bool = True
    tools: bool = False


class Delta(BaseModel):
    type: Literal["delta"] = "delta"
    text: str = Field(min_length=1)


class Usage(BaseModel):
    type: Literal["usage"] = "usage"
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)


class Failure(BaseModel):
    type: Literal["error"] = "error"
    code: Literal[
        "missing_credentials",
        "approval_required",
        "timeout",
        "invalid_response",
        "rate_limit",
        "unavailable",
        "cancelled",
    ]


class Done(BaseModel):
    type: Literal["done"] = "done"
    reason: Literal["stop", "length", "other"] = "stop"


Event = Annotated[Delta | Usage | Failure | Done, Field(discriminator="type")]
events: TypeAdapter[Event] = TypeAdapter(Event)
