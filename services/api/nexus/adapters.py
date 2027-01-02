"""Bounded metadata reads. Only aggregate counts leave the adapter."""

import asyncio
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx


@dataclass(frozen=True)
class Adapter:
    name: str
    resource: str
    scope: str
    url: str = ""
    field: str = ""
    body: dict[str, Any] | None = None


graph = "https://graph.microsoft.com/v1.0/me/"
drive = "https://www.googleapis.com/drive/v3/files?pageSize=50&fields=files(id)"
registry = {
    "github": Adapter(
        "GitHub",
        "repositories",
        "metadata:read",
        "https://api.github.com/installation/repositories?per_page=50",
        "repositories",
    ),
    "gitlab": Adapter(
        "GitLab",
        "projects",
        "read_api",
        "https://gitlab.com/api/v4/projects?membership=true&simple=true&per_page=50",
    ),
    "gmail": Adapter(
        "Gmail",
        "labels",
        "gmail.labels",
        "https://gmail.googleapis.com/gmail/v1/users/me/labels?fields=labels(id)",
        "labels",
    ),
    "outlook": Adapter(
        "Outlook",
        "mail folders",
        "Mail.ReadBasic",
        graph + "mailFolders?$select=id&$top=50",
        "value",
    ),
    "slack": Adapter(
        "Slack",
        "public channels",
        "channels:read",
        "https://slack.com/api/conversations.list?types=public_channel&limit=50",
        "channels",
    ),
    "teams": Adapter(
        "Teams",
        "joined teams",
        "Team.ReadBasic.All",
        graph + "joinedTeams?$select=id",
        "value",
    ),
    "drive": Adapter(
        "Google Drive", "files", "drive.metadata.readonly", drive, "files"
    ),
    "onedrive": Adapter(
        "OneDrive",
        "root entries",
        "Files.Read",
        graph + "drive/root/children?$select=id&$top=50",
        "value",
    ),
    "dropbox": Adapter(
        "Dropbox",
        "root entries",
        "files.metadata.read",
        "https://api.dropboxapi.com/2/files/list_folder",
        "entries",
        {"path": "", "limit": 50},
    ),
    "notion": Adapter(
        "Notion",
        "shared pages",
        "read content",
        "https://api.notion.com/v1/search",
        "results",
        {"page_size": 25, "filter": {"property": "object", "value": "page"}},
    ),
    "trello": Adapter(
        "Trello",
        "boards",
        "read",
        "https://api.trello.com/1/members/me/boards?fields=id",
    ),
    "asana": Adapter(
        "Asana",
        "workspaces",
        "workspaces:read",
        "https://app.asana.com/api/1.0/workspaces?limit=50",
        "data",
    ),
    "gcal": Adapter(
        "Google Calendar",
        "calendars",
        "calendar.calendarlist.readonly",
        "https://www.googleapis.com/calendar/v3/users/me/calendarList?maxResults=50&fields=items(id)",
        "items",
    ),
    "ocal": Adapter(
        "Outlook Calendar",
        "calendars",
        "Calendars.ReadBasic",
        graph + "calendars?$select=id&$top=50",
        "value",
    ),
    "docs": Adapter(
        "Google Docs",
        "documents",
        "drive.metadata.readonly",
        drive + "&q=mimeType%3D'application%2Fvnd.google-apps.document'",
        "files",
    ),
    "office": Adapter(
        "Microsoft Office",
        "Word documents",
        "Files.Read",
        graph + "drive/root/search(q='.docx')?$select=id,name&$top=50",
        "value",
    ),
    "azure": Adapter(
        "Azure",
        "subscriptions",
        "subscriptions/read",
        "https://management.azure.com/subscriptions?api-version=2022-12-01",
        "value",
    ),
    "gcp": Adapter(
        "Google Cloud",
        "projects",
        "cloud-platform.read-only",
        "https://cloudresourcemanager.googleapis.com/v3/projects:search?pageSize=50",
        "projects",
    ),
    "rest": Adapter("REST API", "records", "read", "configured"),
    "models": Adapter("External models", "models", "models:read", "configured", "data"),
    "webhook": Adapter("Webhooks", "accepted events", "signed delivery"),
    "postgres": Adapter("PostgreSQL", "visible tables", "information_schema"),
    "mysql": Adapter("MySQL", "visible tables", "information_schema"),
    "mongo": Adapter("MongoDB", "collections", "listCollections"),
    "aws": Adapter("AWS", "buckets", "s3:ListAllMyBuckets"),
}


def settings(pid: UUID, provider: str) -> dict[str, Any]:
    if provider not in registry:
        return {}
    try:
        directory = Path(os.environ["NEXUS_CONNECTOR_DIR"])
        if not directory.is_absolute():
            return {}
        raw = json.loads((directory / str(pid) / (provider + ".json")).read_text())
        if (
            isinstance(raw, dict)
            and raw.get("scope") == registry[provider].scope
            and raw.get("version")
        ):
            return raw
    except (KeyError, OSError, ValueError):
        pass
    return {}


class Revoked(Exception):
    pass


class Transient(Exception):
    pass


async def fetch(
    provider: str,
    config: dict[str, Any],
    transport: httpx.AsyncBaseTransport | None = None,
) -> int:
    spec = registry[provider]
    url = httpx.URL(config["url"] if spec.url == "configured" else spec.url)
    if url.scheme != "https" or url.userinfo or not config["token"]:
        raise ValueError
    headers = {"Authorization": "Bearer " + config["token"]}
    if provider == "trello":
        headers["Authorization"] = (
            'OAuth oauth_consumer_key="'
            + config["key"]
            + '", oauth_token="'
            + config["token"]
            + '"'
        )
    if provider == "notion":
        headers["Notion-Version"] = "2025-09-03"
    async with httpx.AsyncClient(
        transport=transport, trust_env=False, timeout=4
    ) as client, client.stream(
        "POST" if spec.body else "GET", url, headers=headers, json=spec.body
    ) as r:
        if r.status_code in (401, 403):
            raise Revoked
        if r.status_code in (502, 503, 504):
            raise Transient
        r.raise_for_status()
        data = bytearray()
        async for chunk in r.aiter_bytes(16384):
            data.extend(chunk)
            if len(data) > 1048576:
                raise ValueError
    payload = json.loads(data)
    if provider == "slack" and not payload.get("ok"):
        if payload.get("error") in (
            "token_revoked",
            "invalid_auth",
            "account_inactive",
        ):
            raise Revoked
        raise ValueError
    items = payload[spec.field] if spec.field else payload
    if not isinstance(items, list):
        raise TypeError
    if provider == "office":
        return sum(i["name"].lower().endswith(".docx") for i in items)
    return len(items)


async def snapshot(provider: str, config: dict[str, Any]) -> tuple[int, int]:
    async with asyncio.timeout(12):
        if not registry[provider].url:
            from .data_adapters import count

            return await count(provider, config), 1
        for attempt in (1, 2):
            try:
                return await fetch(provider, config), attempt
            except (httpx.TimeoutException, httpx.NetworkError, Transient):
                if attempt == 2:
                    raise
                await asyncio.sleep(0.25)
    raise ValueError
