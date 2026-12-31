"""Authenticated run snapshots and ordered summary-only event replay."""

import asyncio
import json
from uuid import UUID

import asyncpg
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from .auth import digest
from .health import Settings
from .planning import Plan
from .runs import child


def routes(settings: Settings) -> APIRouter:
    router = APIRouter()
    cookie = (
        "__Host-nexus" if settings.web_origin.startswith("https://") else "nexus_local"
    )

    @router.websocket("/mission/{wid}/{pid}/{rid}")
    async def updates(
        socket: WebSocket,
        wid: UUID,
        pid: UUID,
        rid: UUID,
        cursor: int = Query(default=0, ge=0, le=9223372036854775807),
    ) -> None:
        if (
            socket.headers.get("origin") != settings.web_origin
            or cookie not in socket.cookies
        ):
            await socket.close(code=1008)
            return
        token = digest(socket.cookies[cookie])
        key = wid, pid, rid
        db = await asyncpg.connect(
            settings.database_url.get_secret_value(), timeout=3, command_timeout=5
        )
        try:
            while True:
                async with db.transaction(isolation="repeatable_read", readonly=True):
                    record = await db.fetchrow(
                        """SELECT r.status,r.plan_revision,p.plan FROM runs r JOIN workspaces w ON w.id=r.workspace_id
                    JOIN memberships m ON m.organization_id=w.organization_id
                    JOIN sessions s ON s.user_id=m.user_id
                    JOIN project_plans p ON p.workspace_id=r.workspace_id AND p.project_id=r.project_id AND p.revision=r.plan_revision
                    WHERE r.workspace_id=$1 AND r.project_id=$2 AND r.id=$3 AND s.digest=$4 AND s.expires_at>now()""",
                        *key,
                        token,
                    )
                    if not record:
                        await socket.close(code=1008)
                        return
                    plan = Plan.model_validate_json(record["plan"])
                    rows = await db.fetch(
                        "SELECT id,step_key,status FROM tasks WHERE " + child, *key
                    )
                    events = await db.fetch(
                        "SELECT sequence,kind,payload FROM run_events WHERE "
                        + child
                        + " AND sequence>$4 ORDER BY sequence LIMIT 100",
                        *key,
                        cursor,
                    )
                    high = await db.fetchval(
                        "SELECT coalesce(max(sequence),0) FROM run_events WHERE "
                        + child,
                        *key,
                    )
                if cursor > high:
                    await socket.close(code=1008)
                    return
                if socket.application_state.name == "CONNECTING":
                    await socket.accept()
                ids = {str(r["id"]): r["step_key"] for r in rows}
                states = {r["step_key"]: r["status"] for r in rows}
                timeline = []
                for e in events:
                    payload = json.loads(e["payload"])
                    kind = e["kind"]
                    step = payload.get("step")
                    timeline.append(
                        {
                            "sequence": e["sequence"],
                            "kind": kind
                            if kind
                            in (
                                "run.queued",
                                "task.running",
                                "task.completed",
                                "agent.handoff",
                                "run.completed",
                                "run.cancelled",
                                "run.failed",
                            )
                            else "update",
                            "step": step
                            if step in states
                            else ids.get(payload.get("sender")),
                            "to": ids.get(payload.get("recipient")),
                        }
                    )
                    cursor = e["sequence"]
                await socket.send_json(
                    {
                        "cursor": cursor,
                        "revision": record["plan_revision"],
                        "status": record["status"],
                        "budget": plan.budget,
                        "events": timeline,
                        "tasks": [
                            {
                                "key": t.key,
                                "title": t.title,
                                "owner": t.owner,
                                "needs": t.needs,
                                "status": states[t.key],
                                "cap": t.cap,
                            }
                            for t in plan.tasks
                        ],
                    }
                )
                if cursor < high:
                    continue
                if record["status"] in ("completed", "cancelled", "failed"):
                    await socket.close()
                    return
                try:
                    message = await asyncio.wait_for(socket.receive(), timeout=0.6)
                    if message["type"] == "websocket.disconnect":
                        return
                    await socket.close(code=1008)
                    return
                except TimeoutError:
                    pass
        except WebSocketDisconnect:
            return
        finally:
            await db.close()

    return router
