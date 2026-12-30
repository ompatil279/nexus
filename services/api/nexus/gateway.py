"""Bounded stream adapters. A closed consumer closes the upstream request."""

import asyncio
import json
from collections.abc import AsyncGenerator

import httpx
from pydantic import SecretStr
from pydantic_settings import BaseSettings

from .contracts import Capabilities, Completion, Delta, Done, Event, Failure, Usage


class Models(BaseSettings):
    ollama_model: str = "smollm2:135m"
    ollama_alternatives: list[str] = []

    def local_models(self) -> list[str]:
        return list(
            dict.fromkeys(
                name
                for name in [self.ollama_model, *self.ollama_alternatives]
                if name.strip() and "cloud" not in name.lower()
            )
        )

    hosted_model: str = "gpt-4o-mini"
    hosted_key: SecretStr | None = None


class Gateway:
    def __init__(
        self, config: Models, transport: httpx.AsyncBaseTransport | None = None
    ):
        self.config = config
        self.transport = transport

    def capabilities(self) -> list[Capabilities]:
        return [
            Capabilities(
                provider="ollama",
                model=self.config.ollama_model,
                local=True,
                configured=True,
            ),
            Capabilities(
                provider="hosted",
                model=self.config.hosted_model,
                local=False,
                configured=bool(self.config.hosted_key),
            ),
        ]

    async def stream(
        self, request: Completion, cancel: asyncio.Event | None = None
    ) -> AsyncGenerator[Event, None]:
        hosted = request.provider == "hosted"
        if hosted and not request.allow_external:
            yield Failure(code="approval_required")
            return
        if cancel and cancel.is_set():
            yield Failure(code="cancelled")
            return
        headers = {}
        body: dict[str, object] = {
            "messages": [m.model_dump() for m in request.messages],
            "stream": True,
        }
        if hosted:
            if not self.config.hosted_key:
                yield Failure(code="missing_credentials")
                return
            url = "https://api.openai.com/v1/chat/completions"
            headers["Authorization"] = (
                "Bearer " + self.config.hosted_key.get_secret_value()
            )
            body.update(
                model=self.config.hosted_model,
                max_completion_tokens=request.max_tokens,
                stream_options={"include_usage": True},
            )
        else:
            url = "http://127.0.0.1:11434/api/chat"
            if request.output_schema:
                body["format"] = request.output_schema
            body.update(
                model=self.config.ollama_model,
                options={"num_predict": request.max_tokens},
            )
        usage = Usage()
        reason = "stop"
        try:
            async with (
                asyncio.timeout(120),
                httpx.AsyncClient(
                    transport=self.transport,
                    timeout=httpx.Timeout(45, connect=5),
                    trust_env=False,
                ) as client,
                client.stream("POST", url, headers=headers, json=body) as response,
            ):
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if cancel and cancel.is_set():
                        yield Failure(code="cancelled")
                        return
                    if not line or line.startswith(":"):
                        continue
                    if hosted and line.strip() == "data: [DONE]":
                        yield usage
                        yield ending(reason)
                        return
                    item = json.loads(line.removeprefix("data: ") if hosted else line)
                    if "error" in item:
                        yield Failure(code="unavailable")
                        return
                    if hosted:
                        if item.get("usage"):
                            u = item["usage"]
                            usage = Usage(
                                input_tokens=u.get("prompt_tokens"),
                                output_tokens=u.get("completion_tokens"),
                            )
                        if not item["choices"]:
                            continue
                        choice = item["choices"][0]
                        text = choice["delta"].get("content")
                        reason = choice.get("finish_reason") or reason
                    else:
                        text = item["message"].get("content")
                    if text:
                        yield Delta(text=text)
                    if not hosted and item["done"]:
                        yield Usage(
                            input_tokens=item.get("prompt_eval_count"),
                            output_tokens=item.get("eval_count"),
                        )
                        yield ending(item.get("done_reason", "stop"))
                        return
            yield Failure(code="invalid_response")
        except (TimeoutError, httpx.TimeoutException):
            yield Failure(code="timeout")
        except httpx.HTTPStatusError as error:
            yield Failure(
                code="rate_limit"
                if error.response.status_code == 429
                else "unavailable"
            )
        except httpx.HTTPError:
            yield Failure(code="unavailable")
        except (KeyError, ValueError, IndexError, AttributeError, TypeError):
            yield Failure(code="invalid_response")


def ending(reason: str) -> Done:
    return Done(
        reason="length"
        if reason == "length"
        else "stop"
        if reason == "stop"
        else "other"
    )
