import asyncio
import os
from uuid import uuid4

import asyncpg
from dashboard import account

from nexus.worker import tick


async def check():
    c = account()
    c.timeout = 30
    wid = c.post("create", json={"name": "Parallel"}).json()["id"]
    pid = c.post("new-project", json={"workspace_id": wid, "name": "Launch"}).json()[
        "id"
    ]
    scope = {"workspace_id": wid, "project_id": pid}
    goal = "Startup financial model and competitor analysis"
    plan = (
        c.post("generate-plan", json={**scope, "goal": goal, "method": "rules"})
        .raise_for_status()
        .json()
    )
    c.post("save-plan", json={**scope, "revision": 0, "plan": plan}).raise_for_status()
    launch = {**scope, "revision": 1, "request_key": str(uuid4())}
    assert c.post("start-run", json=launch).status_code == 409
    c.post("accept-plan", json={**scope, "revision": 1}).raise_for_status()
    run = c.post("start-run", json=launch).raise_for_status().json()
    assert c.post("start-run", json=launch).json() == run
    db = await asyncpg.connect(os.environ["DATABASE_URL"])
    other = await asyncpg.connect(os.environ["DATABASE_URL"])
    calls = []
    blocked = asyncio.Event()
    stopped = asyncio.Event()

    async def handler(goal, task, inputs, settings):
        calls.append(task.key)
        if task.key == "T03" and calls.count("T03") == 1:
            blocked.set()
            try:
                await asyncio.sleep(20)
            finally:
                stopped.set()
        if task.key == "T04":
            assert set(inputs) == {"T02", "T03"}
        return "Fixture output " + task.key

    job = asyncio.create_task(tick(db, handler))
    await asyncio.wait_for(blocked.wait(), 5)
    assert not await tick(other, handler)
    async with asyncio.timeout(5):
        while not await other.fetchval(
            "SELECT result FROM tasks WHERE run_id=$1 AND step_key='T02'", run["run_id"]
        ):
            await asyncio.sleep(0.05)
    job.cancel()
    await asyncio.gather(job, return_exceptions=True)
    assert stopped.is_set()
    await db.close()
    assert await tick(other, handler)
    assert not await tick(other, handler)
    assert (
        calls.count("T02") == 1 and calls.count("T03") == 2 and calls.count("T04") == 1
    )
    assert (
        await other.fetchval(
            "SELECT count(*) FROM run_events WHERE run_id=$1 AND kind='agent.handoff'",
            run["run_id"],
        )
        == 5
    )
    summary = c.post("run-result", json={**scope, **run}).json()
    assert summary["status"] == "completed" and "T05" in summary["output"]
    assert (
        await other.fetchval(
            "SELECT count(*) FROM artifacts WHERE run_id=$1", run["run_id"]
        )
        == 1
    )
    assert account().post("run-result", json={**scope, **run}).status_code == 403
    calls.clear()
    blocked.clear()
    stopped.clear()
    second = c.post("start-run", json={**launch, "request_key": str(uuid4())}).json()
    job = asyncio.create_task(tick(other, handler))
    await asyncio.wait_for(blocked.wait(), 5)
    c.post("cancel-run", json={**scope, **second}).raise_for_status()
    await asyncio.wait_for(job, 3)
    assert stopped.is_set()
    assert c.post("run-result", json={**scope, **second}).json() == {
        "status": "cancelled",
        "output": None,
    }
    if os.getenv("MODEL_RUN"):
        third = c.post("start-run", json={**launch, "request_key": str(uuid4())}).json()
        assert await tick(other)
        result = c.post("run-result", json={**scope, **third}).json()
        assert result["status"] == "completed" and result["output"], result
        print("Local model artifact characters", len(result["output"]))
    await other.close()
    print("Parallel checkpoint, join, idempotency, isolation and cancellation passed")


asyncio.run(check())
