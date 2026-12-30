"""Disposable stack only. Attach synthetic data to a fresh test identity."""

import asyncio
import os
import secrets
from pathlib import Path

import asyncpg
import httpx

base = "http://127.0.0.1:8000/auth/"
headers = {"origin": "http://127.0.0.1:3000", "x-nexus-request": "1"}


async def seed(uid):
    conn = await asyncpg.connect(os.environ["DATABASE_URL"])
    try:
        async with conn.transaction():
            await conn.execute(Path("database/fixtures/sample.sql").read_text())
            org = await conn.fetchval(
                "select organization_id from workspaces where name='Sample' and xmin::text=pg_current_xact_id()::text"
            )
            await conn.execute(
                "INSERT INTO memberships VALUES($1,$2,'owner')", org, uid
            )
            return await conn.fetchval(
                "SELECT count(*) FROM tasks t JOIN workspaces w ON w.id=t.workspace_id WHERE w.organization_id=$1",
                org,
            )
    finally:
        await conn.close()


def account():
    c = httpx.Client(base_url=base, headers=headers, trust_env=False)
    c.post(
        "signup",
        json={
            "email": secrets.token_hex(6) + "@example.org",
            "password": secrets.token_hex(16),
        },
    ).raise_for_status()
    return c


if __name__ == "__main__":
    client = account()
    sql = asyncio.run(seed(client.get("session").json()["id"]))
    items = {
        w["name"]: {"workspace_id": w["id"]} for w in client.get("workspaces").json()
    }
    report = client.post("dashboard", json=items["Sample"]).raise_for_status().json()
    assert report["totals"]["tasks"] == sql == 2
    assert report["totals"] == {
        "projects": 1,
        "agents": 1,
        "artifacts": 1,
        "events": 1,
        "tasks": 2,
        "completed": 1,
    }
    assert report["workload"][0]["running"] == 1
    assert report["runs"] == [{"status": "running", "total": 1}]
    project = {"project_id": report["projects"][0]["id"]}
    assert (
        client.post("project", json=items["Sample"] | project).json()["runs"][0][
            "tasks"
        ]
        == 2
    )
    assert client.post("project", json=items["Empty"] | project).status_code == 404
    assert not any(
        client.post("dashboard", json=items["Empty"]).json()["totals"].values()
    )
    assert account().post("dashboard", json=items["Sample"]).status_code == 403
    print("Dashboard SQL comparisons passed")
