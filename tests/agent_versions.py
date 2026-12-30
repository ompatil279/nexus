import asyncio
import os

import asyncpg
from dashboard import account

from nexus.agents import pin


async def exercise():
    c = account()
    wid = c.post("create", json={"name": "Lab"}).json()["id"]
    scope = {"workspace_id": wid}
    pid = c.post("new-project", json={**scope, "name": "Demo"}).json()["id"]
    data = c.post("agents", json=scope).raise_for_status().json()
    assert len(data["templates"]) == 36
    d = next(t for t in data["templates"] if t["role"] == "Research Analyst")
    body = {**scope, "expected_revision": 0, "definition": d}
    assert (
        c.post(
            "publish", json={**body, "definition": {**d, "tools": ["shell"]}}
        ).status_code
        == 422
    )
    assert account().post("publish", json=body).status_code == 403
    aid = c.post("publish", json=body).raise_for_status().json()["agent_id"]
    assert c.post("publish", json=body).status_code == 409
    db = await asyncpg.connect(os.environ["DATABASE_URL"])
    try:

        async def start():
            return await db.fetchval(
                "INSERT INTO runs(workspace_id,project_id) VALUES($1,$2) RETURNING id",
                wid,
                pid,
            )

        run = await start()
        assert await pin(db, wid, pid, run, aid) == d
        change = {
            **body,
            "agent_id": aid,
            "expected_revision": 1,
            "definition": {**d, "seconds": 30},
        }
        assert c.post("publish", json=change).raise_for_status().json()["revision"] == 2
        assert c.post("publish", json=change).status_code == 409
        assert await pin(db, wid, pid, run, aid) == d
        assert await pin(db, wid, pid, await start(), aid) == change["definition"]
        history = c.post("revisions", json={**scope, "agent_id": aid}).json()
        assert [row["revision"] for row in history] == [2, 1]
        for statement in [
            "UPDATE agent_revisions SET definition='{}' WHERE workspace_id=$1",
            "DELETE FROM run_agents WHERE workspace_id=$1",
        ]:
            try:
                await db.execute(statement, wid)
            except asyncpg.RaiseError:
                continue
            raise AssertionError("Mutable revision")
    finally:
        await db.close()
    print(
        "Role catalogue, scoped publication, stale edit and immutable run bindings passed"
    )


asyncio.run(exercise())
