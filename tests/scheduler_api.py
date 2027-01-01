"""Disposable database. No Temporal worker running in this test."""

import asyncio
import os
from datetime import timedelta

import asyncpg
from dashboard import account
from durable import setup

from nexus.scheduler import tick

c, scope, _ = setup()
body = {
    **scope,
    "revision": 1,
    "cron": "0 0 * * *",
    "zone": "Asia/Kolkata",
    "missed": "once",
}
assert len(c.post("preview-schedule", json=body).raise_for_status().json()) == 3
assert (
    c.post("preview-schedule", json={**body, "zone": "Invalid/Place"}).status_code
    == 422
)
assert account().post("new-schedule", json=body).status_code == 403
key = c.post("new-schedule", json=body).raise_for_status().json()["id"]


def pause(value):
    c.post(
        "pause-schedule", json={**scope, "id": key, "paused": value}
    ).raise_for_status()


def listing():
    return c.post("schedules", json=scope).raise_for_status().json()[0]


pause(True)
assert listing()["paused"]
pause(False)
assert not listing()["paused"]


async def simulate():
    db, other = await asyncio.gather(
        *(asyncpg.connect(os.environ["DATABASE_URL"]) for _ in range(2))
    )
    try:
        due = await db.fetchval("SELECT next_at FROM schedules WHERE id=$1", key)
        assert due.hour == 18 and due.minute == 30
        results = await asyncio.gather(tick(db, due), tick(other, due))
        assert sorted(results) == [False, True]
        assert not await tick(db, due)
        assert listing()["history"][0]["result"] == "dispatched"
        assert await tick(db, due + timedelta(days=1))
        assert listing()["history"][0]["result"] == "overlap"
        await db.execute(
            "UPDATE executions SET status='completed' WHERE project_id=$1",
            scope["project_id"],
        )
        assert await tick(db, due + timedelta(days=4, minutes=2))
        assert listing()["history"][0]["result"] == "dispatched"
        await db.execute("UPDATE schedules SET missed='skip' WHERE id=$1", key)
        assert await tick(db, due + timedelta(days=6, minutes=1))
        assert listing()["history"][0]["result"] == "missed"
        await db.execute(
            "UPDATE memberships SET role='member' WHERE organization_id=(SELECT organization_id FROM workspaces WHERE id=$1)",
            scope["workspace_id"],
        )
        assert await tick(db, due + timedelta(days=7))
        assert listing()["paused"] and listing()["history"][0]["result"] == "permission"
        assert (
            await db.fetchval(
                "SELECT count(*) FROM executions WHERE project_id=$1",
                scope["project_id"],
            )
            == 2
        )
    finally:
        await db.close()
        await other.close()


asyncio.run(simulate())
print("Concurrent ticks, overlap, missed policies and revoked rights passed")
