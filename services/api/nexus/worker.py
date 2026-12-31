"""One run per worker process, up to two concurrent local model calls per run."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

import asyncpg

from .definitions import Definition
from .handoffs import deliver, dispatch, event
from .health import Settings
from .orchestration import Results, execute, local
from .planning import Plan, Task
from .runs import child, terminal, where

Handler = Callable[[str, Task, Results, Definition], Awaitable[str]]
Key = tuple[UUID, UUID, UUID]


async def work(db: Any, key: Key, handler: Handler = local) -> None:
    row = await db.fetchrow(
        "UPDATE runs SET status='running' WHERE "
        + where
        + " AND status IN ('queued','running') RETURNING plan_revision",
        *key,
    )
    if not row:
        return
    raw = await db.fetchval(
        "SELECT plan FROM project_plans WHERE workspace_id=$1 AND project_id=$2 AND revision=$3",
        key[0],
        key[1],
        row["plan_revision"],
    )
    plan = Plan.model_validate_json(raw)
    records = await db.fetch(
        "SELECT step_key,id,result,settings FROM tasks WHERE " + child, *key
    )
    rows = {r["step_key"]: r for r in records}
    prior = {k: r["result"] for k, r in rows.items() if r["result"] is not None}
    lock = asyncio.Lock()

    async def checkpoint(step: str) -> None:
        await dispatch(
            db,
            key,
            rows[step]["id"],
            [rows[t.key]["id"] for t in plan.tasks if step in t.needs],
        )

    async with db.transaction():
        await db.fetchval("SELECT 1 FROM runs WHERE " + where + " FOR UPDATE", *key)
        for step in prior:
            await checkpoint(step)
    await deliver(db, key)

    async def invoke(t: Task, inputs: Results) -> str:
        r = rows[t.key]
        async with lock, db.transaction():
            await db.fetchval("SELECT 1 FROM runs WHERE " + where + " FOR UPDATE", *key)
            if not await db.fetchval(
                "UPDATE tasks SET status='running' WHERE "
                + child
                + " AND id=$4 AND status IN ('queued','running') RETURNING id",
                *key,
                r["id"],
            ):
                raise RuntimeError("Task stopped")
            await event(db, key, "task.running", {"step": t.key})
        value = await handler(
            plan.goal, t, inputs, Definition.model_validate_json(r["settings"])
        )
        async with lock:
            async with db.transaction():
                if (
                    await db.fetchval(
                        "SELECT status FROM runs WHERE " + where + " FOR UPDATE", *key
                    )
                    != "running"
                ):
                    raise RuntimeError("Run stopped")
                await db.execute(
                    "UPDATE tasks SET status='completed',result=$5 WHERE "
                    + child
                    + " AND id=$4 AND status='running'",
                    *key,
                    r["id"],
                    value,
                )
                await event(db, key, "task.completed", {"step": t.key})
                await checkpoint(t.key)
            await deliver(db, key)
        return value

    job = asyncio.create_task(execute(plan, invoke, prior))
    try:
        while not job.done():
            await asyncio.wait({job}, timeout=0.25)
            async with lock:
                if (
                    await db.fetchval("SELECT status FROM runs WHERE " + where, *key)
                    != "running"
                ):
                    return
        results = await job
        used = {k for t in plan.tasks for k in t.needs}
        sinks = [t for t in plan.tasks if t.key not in used]
        body = "\n\n".join(f"## {t.title}\n\n{results[t.key]}" for t in sinks)
        async with db.transaction():
            if (
                await db.fetchval(
                    "SELECT status FROM runs WHERE " + where + " FOR UPDATE", *key
                )
                != "running"
            ):
                return
            await db.execute(
                """INSERT INTO artifacts(workspace_id,project_id,run_id,task_id,name,effect_key,body)
                VALUES($1,$2,$3,$4,'Final report.md','final',$5) ON CONFLICT DO NOTHING""",
                *key,
                rows[sinks[0].key]["id"],
                body,
            )
            await terminal(db, key, "completed")
    finally:
        job.cancel()
        await asyncio.gather(job, return_exceptions=True)


async def tick(db: Any, handler: Handler = local) -> bool:
    candidates = await db.fetch("""SELECT workspace_id,project_id,id FROM runs WHERE plan_revision IS NOT NULL
        AND status IN ('queued','running') ORDER BY created_at""")
    for r in candidates:
        key = (r["workspace_id"], r["project_id"], r["id"])
        token = int.from_bytes(key[2].bytes[:8], signed=True)
        if not await db.fetchval("SELECT pg_try_advisory_lock($1::bigint)", token):
            continue
        try:
            await work(db, key, handler)
        except (ValueError, TimeoutError, RuntimeError):
            async with db.transaction():
                if (
                    await db.fetchval(
                        "SELECT status FROM runs WHERE " + where + " FOR UPDATE", *key
                    )
                    == "running"
                ):
                    await terminal(db, key, "failed")
        finally:
            await db.execute("SELECT pg_advisory_unlock($1::bigint)", token)
        return True
    return False


async def main() -> None:
    settings = Settings()  # type: ignore[call-arg]
    db = await asyncpg.connect(settings.database_url.get_secret_value())
    try:
        while True:
            if not await tick(db):
                await asyncio.sleep(1)
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
