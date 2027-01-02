"""Installation grants are acquired per request, limited to one operator-bound repository."""

import base64
import json
import os
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx
import jwt
from fastapi import HTTPException
from pydantic import BaseModel, Field


class Binding(BaseModel):
    installation: int = Field(gt=0)
    repository_id: int = Field(gt=0)
    repository: str = Field(pattern=r"^[a-zA-Z0-9_-]+/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*$")


def binding(pid: UUID) -> Binding:
    try:
        return Binding.model_validate(
            json.loads(os.environ["NEXUS_GITHUB_PROJECTS"])[str(pid)]
        )
    except (KeyError, ValueError, TypeError):
        raise HTTPException(
            503, "No GitHub App repository configured for this project."
        ) from None


def signature() -> str:
    try:
        now = int(time.time())
        return jwt.encode(
            {
                "iss": os.environ["NEXUS_GITHUB_CLIENT_ID"],
                "iat": now - 60,
                "exp": now + 480,
            },
            Path(os.environ["NEXUS_GITHUB_KEY_FILE"]).read_bytes(),
            algorithm="RS256",
        )
    except (KeyError, ValueError, TypeError, OSError, jwt.PyJWTError):
        raise HTTPException(503, "GitHub App signing unavailable.") from None


class GitHub:
    def __init__(
        self, repo: Binding, transport: httpx.AsyncBaseTransport | None = None
    ):
        self.repo = repo
        self.transport = transport
        self.token = ""
        self.root = "/repos/" + repo.repository

    async def call(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        missing: bool = False,
    ) -> Any:
        try:
            async with httpx.AsyncClient(
                base_url="https://api.github.com",
                trust_env=False,
                transport=self.transport,
                timeout=7,
            ) as client:
                response = await client.request(
                    method,
                    path,
                    json=payload,
                    headers={
                        "Authorization": "Bearer " + self.token,
                        "Accept": "application/vnd.github+json",
                    },
                )
            if missing and response.status_code == 404:
                return None
            if response.status_code in (401, 403, 404):
                raise HTTPException(
                    403, "GitHub access denied. Check the installation and permissions."
                )
            if response.status_code in (409, 422):
                raise HTTPException(
                    409,
                    "GitHub rejected the change. Inspect the remote before retrying.",
                )
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError):
            raise HTTPException(
                502, "GitHub request failed. Check remote state before retrying."
            ) from None

    async def connect(self, write: bool = False) -> None:
        self.token = signature()
        permissions = {"contents": "read"}
        if write:
            permissions = {"contents": "write", "pull_requests": "write"}
        grant = await self.call(
            "POST",
            f"/app/installations/{self.repo.installation}/access_tokens",
            {"repository_ids": [self.repo.repository_id], "permissions": permissions},
        )
        if not grant.get("token") or any(
            grant.get("permissions", {}).get(k) != v for k, v in permissions.items()
        ):
            raise HTTPException(403, "Missing GitHub permissions.")
        self.token = grant["token"]
        repo = await self.call("GET", self.root)
        if repo.get("id") != self.repo.repository_id or repo.get("archived"):
            raise HTTPException(409, "Repository binding changed or archived.")

    async def branches(self) -> list[str]:
        rows = await self.call("GET", self.root + "/branches?per_page=100")
        return [b["name"] for b in rows]

    async def head(self, branch: str) -> str:
        row = await self.call(
            "GET", self.root + "/git/ref/heads/" + quote(branch, safe="/")
        )
        if row["ref"] != "refs/heads/" + branch:
            raise HTTPException(409, "Unknown base branch.")
        return str(row["object"]["sha"])

    async def read(self, path: str, sha: str) -> tuple[str, str]:
        parent = await self.call("GET", self.root + "/git/commits/" + sha)
        tree = parent["tree"]["sha"]
        parts = path.split("/")
        for i, name in enumerate(parts):
            data = await self.call("GET", self.root + "/git/trees/" + tree)
            if data.get("truncated"):
                raise HTTPException(422, "Directory too large to verify.")
            item = next(
                (entry for entry in data["tree"] if entry["path"] == name), None
            )
            if not item:
                return "", "100644"
            if i < len(parts) - 1:
                if item["type"] != "tree":
                    raise HTTPException(422, "Parent must be a directory.")
                tree = item["sha"]
                continue
            if (
                item["mode"] not in ("100644", "100755")
                or item["type"] != "blob"
                or item.get("size", 100001) > 100000
            ):
                raise HTTPException(422, "Choose a small regular file.")
            blob = await self.call("GET", self.root + "/git/blobs/" + item["sha"])
            try:
                text = base64.b64decode(blob["content"]).decode()
                if chr(0) in text or blob["encoding"] != "base64":
                    raise ValueError
                return text, item["mode"]
            except ValueError:
                raise HTTPException(422, "Unsupported file encoding.") from None
        raise HTTPException(422, "Invalid path")
