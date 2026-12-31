"""Only deployment-configured sources are addressable. No caller SQL or URLs."""

import asyncio
import csv
import io
import re
from html.parser import HTMLParser
from typing import Literal
from urllib.parse import urlsplit

import asyncpg
import httpx
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings

from .workspaces import Project

MAX = 5 * 1024 * 1024


class Feed(Project):
    label: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    kind: Literal["website", "github", "postgres"]
    location: SecretStr


class Catalog(BaseSettings):
    vault_feeds: list[Feed] = []


def available(body: Project) -> list[Feed]:
    return [
        f
        for f in Catalog().vault_feeds
        if (f.workspace_id, f.project_id) == (body.workspace_id, body.project_id)
    ]


class Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style", "template", "noscript", "head"):
            self.hidden += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "template", "noscript", "head"):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data: str) -> None:
        if not self.hidden and data.strip():
            self.parts.append(data.strip())


async def view(dsn: str) -> bytes:
    db = await asyncpg.connect(dsn, timeout=3, command_timeout=4)
    try:
        with io.StringIO() as out:
            writer = csv.writer(out)
            async with db.transaction(readonly=True):
                rows = 0
                async for row in db.cursor(
                    "SELECT * FROM public.nexus_export LIMIT 1001", prefetch=5
                ):
                    if not out.tell():
                        writer.writerow(row.keys())
                    writer.writerow(row.values())
                    rows += 1
                    if out.tell() > MAX or rows > 1000:
                        raise ValueError("View too large")
            return out.getvalue().encode()
    finally:
        await db.close()


async def snapshot(
    feed: Feed, transport: httpx.AsyncBaseTransport | None = None
) -> bytes:
    location = feed.location.get_secret_value()
    async with asyncio.timeout(7):
        if feed.kind == "postgres":
            data = await view(location)
        else:
            parts = urlsplit(location)
            if (
                parts.scheme != "https"
                or not parts.hostname
                or parts.username
                or parts.password
                or parts.query
                or parts.fragment
                or parts.port not in (None, 443)
            ):
                raise ValueError("Expected a fixed HTTPS location")
            if feed.kind == "github" and not re.fullmatch(
                r"https://raw\.githubusercontent\.com/[\w.-]+/[\w.-]+/[0-9a-f]{40}/[\w./-]+",
                location,
            ):
                raise ValueError("Repository file requires an immutable revision")
            result = bytearray()
            async with httpx.AsyncClient(
                transport=transport, trust_env=False, follow_redirects=False, timeout=4
            ) as client, client.stream(
                "GET", location, headers={"Accept-Encoding": "identity"}
            ) as response:
                response.raise_for_status()
                if (
                    response.headers.get("content-encoding", "identity")
                    != "identity"
                ):
                    raise ValueError("Unsupported encoding")
                async for chunk in response.aiter_bytes():
                    result.extend(chunk)
                    if len(result) > MAX:
                        raise ValueError("Too large")
            text = result.decode("utf-8-sig")
            if feed.kind == "website":
                parser = Text()
                parser.feed(text)
                parser.close()
                text = "\n".join(parser.parts)
            data = text.encode()
        if not data.strip() or len(data) > MAX or b"\x00" in data:
            raise ValueError("Empty or unsupported input")
        return data
