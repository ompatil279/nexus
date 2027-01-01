"""One transaction per tick. Skip locked projects to allow multiple dispatchers."""

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException

from .executions import Start, enqueue
from .schedules import upcoming


async def tick(db: Any, now: datetime | None = None) -> bool:
    now = now or datetime.now(UTC)
    async with db.transaction():
        r = await db.fetchrow(
            """SELECT s.* FROM schedules s JOIN projects p ON (s.workspace_id,s.project_id)=(p.workspace_id,p.id)
          WHERE NOT paused AND next_at <= $1 ORDER BY next_at,s.id LIMIT 1 FOR UPDATE OF p,s SKIP LOCKED""",
            now,
        )
        if not r:
            return False
        execution = None
        pause = False
        due = r["next_at"]
        following = upcoming(r["cron"], r["zone"], now, 1)[0]
        if now - due >= timedelta(minutes=1) and r["missed"] == "skip":
            result = "missed"
        else:
            try:
                body = Start(
                    workspace_id=r["workspace_id"],
                    project_id=r["project_id"],
                    revision=r["revision"],
                )
                execution = await enqueue(db, body, r["owner_id"])
                result = "dispatched"
            except HTTPException as exc:
                if exc.status_code == 409:
                    result = "overlap"
                else:
                    result = "permission" if exc.status_code == 403 else "invalid"
                    pause = True
        await db.execute(
            "INSERT INTO schedule_ticks(schedule_id,due,result,execution_id) VALUES($1,$2,$3,$4)",
            r["id"],
            due,
            result,
            execution,
        )
        await db.execute(
            "UPDATE schedules SET next_at=$2,paused=$3 WHERE id=$1",
            r["id"],
            following,
            pause,
        )
        return True
