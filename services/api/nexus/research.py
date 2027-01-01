"""Read explicitly approved encyclopedia articles. No model, tools or active markup."""

import asyncio
import hashlib
import re
from datetime import UTC, datetime
from typing import Annotated, Any

import httpx
from pydantic import Field, StrictBool, StringConstraints

from .catalog import Text
from .workspaces import Project

Title = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=80,
        pattern=r"^[\p{L}\p{N}][\p{L}\p{N} .'()+,_-]*$",
    ),
]


class Comparison(Project):
    subjects: list[Title] = Field(min_length=2, max_length=6)
    focus: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)
    ]
    approved: StrictBool = False


def plan(body: Comparison) -> list[dict[str, str]]:
    pages = {}
    for subject in body.subjects:
        name = " ".join(subject.replace("_", " ").split())
        name = name[0].upper() + name[1:]
        url = str(httpx.URL("https://en.wikipedia.org/wiki/" + name.replace(" ", "_")))
        pages[url] = {"title": name, "url": url}
    if len(pages) < 2:
        raise ValueError("Select at least two different articles.")
    return list(pages.values())


async def read(client: httpx.AsyncClient, url: str) -> str:
    async with asyncio.timeout(6), client.stream("GET", url) as response:
        response.raise_for_status()
        if (
            response.headers.get("content-encoding", "identity") != "identity"
            or response.headers.get("content-type", "").split(";")[0] != "text/html"
        ):
            raise ValueError
        data = bytearray()
        async for chunk in response.aiter_bytes():
            data.extend(chunk)
            if len(data) > 2_000_000:
                raise ValueError
    parser = Text()
    parser.feed(data.decode("utf-8"))
    parser.close()
    text = " ".join(" ".join(parser.parts).split())
    if not text or "\x00" in text:
        raise ValueError
    return text


def passage(text: str, focus: str) -> str:
    terms = set(re.findall(r"\w+", focus.casefold()))
    lines = re.split(r"(?<=[.!?])\s+", text)

    def score(line: str) -> int:
        return len(terms.intersection(re.findall(r"\w+", line.casefold())))

    best = max(lines, key=score)
    if not score(best):
        return ""
    if len(best) <= 600:
        return best
    match = next(m for m in re.finditer(r"\w+", best) if m.group().casefold() in terms)
    start = max(0, match.start() - 180)
    return best[start : start + 600]


async def collect(
    body: Comparison, transport: httpx.AsyncBaseTransport | None = None
) -> list[dict[str, Any]]:
    if not body.approved:
        raise ValueError("Approve the listed requests first.")
    pages = plan(body)
    async with httpx.AsyncClient(
        transport=transport,
        trust_env=False,
        follow_redirects=False,
        timeout=4,
        headers={
            "Accept-Encoding": "identity",
            "User-Agent": "NexusResearch/1.0 (https://github.com/ompatil279/nexus)",
        },
    ) as client:
        results = await asyncio.gather(
            *(read(client, p["url"]) for p in pages), return_exceptions=True
        )
    rows: list[dict[str, Any]] = []
    seen: dict[str, str] = {}
    for page, result in zip(pages, results, strict=True):
        row: dict[str, Any] = {
            **page,
            "checked": datetime.now(UTC).isoformat(),
            "state": "unavailable",
        }
        rows.append(row)
        if isinstance(result, (httpx.HTTPError, ValueError, TimeoutError)):
            continue
        if isinstance(result, BaseException):
            raise result
        digest = hashlib.sha256(result.encode()).hexdigest()
        if digest in seen:
            row.update(state="duplicate", original=seen[digest])
            continue
        seen[digest] = page["title"]
        excerpt = passage(result, body.focus)
        row.update(
            state="excerpt" if excerpt else "no match", digest=digest, excerpt=excerpt
        )
    return rows
