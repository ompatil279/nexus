"""Project-scoped read consent and authenticated inbound event counts."""

import hashlib
import hmac
import json
import time
from collections.abc import Callable
from typing import Annotated, Any, Literal
from uuid import UUID

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import StrictBool

from . import adapters, health
from .plans import scope
from .workspaces import Project


class Operation(Project):
    provider: str
    operation: Literal["connect", "sync", "revoke"]
    consent: StrictBool = False
    generation: UUID | None = None


where = " WHERE workspace_id=$1 AND project_id=$2 AND provider=$3"


def version(config: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    @router.post("/connectors")
    async def catalog(body: Project, user: User, db: Db) -> list[dict[str, Any]]:
        key = await scope(db, body, user["id"], True)
        rows = await db.fetch(
            "SELECT * FROM connectors WHERE workspace_id=$1 AND project_id=$2", *key
        )
        result = []
        for provider, spec in adapters.registry.items():
            row = next((r for r in rows if r["provider"] == provider), None)
            config = adapters.settings(key[1], provider)
            state = "disconnected" if config else "unconfigured"
            if row:
                state = (
                    "revoked"
                    if row["revoked_at"]
                    else row["state"]
                    if config and version(config) == row["config_version"]
                    else "changed"
                )
            result.append(
                {
                    "provider": provider,
                    "name": spec.name,
                    "resource": spec.resource,
                    "scope": spec.scope,
                    "state": state,
                    "configured": bool(config),
                    "generation": row["generation"] if row else None,
                    "amount": row["amount"] if row else None,
                    "checked_at": row["checked_at"] if row else None,
                    "attempts": row["attempts"] if row else None,
                }
            )
        return result

    @router.post("/connector-action")
    async def action(body: Operation, user: User, db: Db) -> dict[str, str]:
        provider = body.provider
        if provider not in adapters.registry:
            raise HTTPException(422, "Unknown integration")
        async with db.transaction():
            key = await scope(db, body, user["id"], True)
            args = (*key, provider)
            row = await db.fetchrow(
                "SELECT * FROM connectors" + where + " FOR UPDATE", *args
            )
            if (row["generation"] if row else None) != body.generation:
                raise HTTPException(409, "Consent changed. Refresh connections.")
            config = adapters.settings(body.project_id, provider)
            if body.operation == "revoke":
                if not row:
                    raise HTTPException(409, "Unknown grant.")
                await db.execute(
                    "UPDATE connectors SET generation=gen_random_uuid(),revoked_at=now(),state='revoked',amount=NULL"
                    + where,
                    *args,
                )
                return {"state": "revoked"}
            if not config:
                raise HTTPException(409, "Operator configuration required.")
            if body.operation == "connect":
                if not body.consent:
                    raise HTTPException(422, "Consent required.")
                if provider == "webhook" and len(config.get("key", "")) < 32:
                    raise HTTPException(422, "Configure a webhook key.")
                await db.execute(
                    """INSERT INTO connectors(workspace_id,project_id,provider,config_version,granted_by)
                    VALUES ($1,$2,$3,$4,$5) ON CONFLICT(workspace_id,project_id,provider)
                    DO UPDATE SET config_version=$4,granted_by=$5,granted_at=now(),generation=gen_random_uuid(),
                    revoked_at=NULL,state='ready',checked_at=NULL,amount=NULL,attempts=NULL""",
                    *args,
                    version(config),
                    user["id"],
                )
                return {"state": "ready"}
            if (
                not row
                or row["revoked_at"]
                or row["config_version"] != version(config)
                or provider == "webhook"
            ):
                raise HTTPException(409, "Active matching consent required.")
            state = "healthy"
            amount = attempts = None
            try:
                amount, attempts = await adapters.snapshot(provider, config)
            except adapters.Revoked:
                state = "revoked"
            except Exception:  # noqa: BLE001 - provider errors can contain credentials
                state = "failed"
            await db.execute(
                """UPDATE connectors SET state=$4,amount=$5,attempts=$6,checked_at=now(),
            revoked_at=CASE WHEN $4='revoked' THEN now() ELSE NULL END,
            generation=CASE WHEN $4='revoked' THEN gen_random_uuid() ELSE generation END"""
                + where,
                *args,
                state,
                amount,
                attempts,
            )
            return {"state": state}


def incoming(settings: health.Settings) -> APIRouter:
    router = APIRouter()

    @router.post("/hooks/{wid}/{pid}")
    async def receive(wid: UUID, pid: UUID, request: Request) -> dict[str, bool]:
        try:
            stamp = int(request.headers["x-nexus-time"])
            event = UUID(request.headers["x-nexus-delivery"])
            if abs(time.time() - stamp) > 300:
                raise ValueError
        except (KeyError, ValueError, OverflowError):
            raise HTTPException(401, "Invalid delivery.") from None
        config = adapters.settings(pid, "webhook")
        secret = config.get("key", "")
        if len(secret) < 32:
            raise HTTPException(401, "Unavailable.")
        message = bytearray(f"{wid}.{pid}.{stamp}.{event}.".encode())
        async for chunk in request.stream():
            if len(message) + len(chunk) > 65536:
                raise HTTPException(413, "Event too large.")
            message.extend(chunk)
        expected = hmac.digest(secret.encode(), message, "sha256").hex()
        if not hmac.compare_digest(
            expected.encode(), request.headers.get("x-nexus-signature", "").encode()
        ):
            raise HTTPException(401, "Invalid signature.")
        db = await asyncpg.connect(
            settings.database_url.get_secret_value(), timeout=3, command_timeout=5
        )
        try:
            async with db.transaction():
                args = (wid, pid, "webhook")
                row = await db.fetchrow(
                    "SELECT * FROM connectors" + where + " FOR UPDATE", *args
                )
                if (
                    not row
                    or row["revoked_at"]
                    or row["config_version"] != version(config)
                ):
                    raise HTTPException(403, "Inactive.")
                if not await db.fetchval(
                    "INSERT INTO deliveries(workspace_id,project_id,delivery_id) VALUES($1,$2,$3) ON CONFLICT DO NOTHING RETURNING delivery_id",
                    wid,
                    pid,
                    event,
                ):
                    raise HTTPException(409, "Already received.")
                await db.execute(
                    "UPDATE connectors SET amount=coalesce(amount,0)+1,checked_at=now(),state='healthy'"
                    + where,
                    *args,
                )
        finally:
            await db.close()
        return {"accepted": True}

    return router
