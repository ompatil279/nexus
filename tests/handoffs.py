import asyncio
import os
from uuid import UUID, uuid4

import asyncpg
from dashboard import account

from nexus.handoffs import Handoff, deliver, enqueue


async def check():
    client = account()
    wid = client.post("create", json={"name": "Dispatch"}).json()["id"]
    db = await asyncpg.connect(os.environ["DATABASE_URL"])
    try:

        async def setup():
            pid = await db.fetchval(
                "INSERT INTO projects(workspace_id,name) VALUES($1,'Demo') RETURNING id",
                wid,
            )
            run = await db.fetchval(
                "INSERT INTO runs(workspace_id,project_id) VALUES($1,$2) RETURNING id",
                wid,
                pid,
            )
            tasks = await db.fetch(
                "INSERT INTO tasks(workspace_id,project_id,run_id,title) SELECT $1,$2,$3,'Task '||i FROM generate_series(1,3) i RETURNING id",
                wid,
                pid,
                run,
            )
            return (UUID(wid), pid, run), [r["id"] for r in tasks]

        key, t = await setup()
        foreign, f = await setup()
        aid = await db.fetchval(
            "INSERT INTO artifacts(workspace_id,project_id,run_id,task_id,name) VALUES($1,$2,$3,$4,'Evidence') RETURNING id",
            *key,
            t[0],
        )
        first = Handoff(
            workspace_id=key[0],
            project_id=key[1],
            run_id=key[2],
            sequence=1,
            correlation_id=uuid4(),
            sender=t[0],
            recipient=t[1],
            artifact_id=aid,
        )
        second = first.model_copy(
            update={"sequence": 2, "correlation_id": uuid4(), "recipient": t[2]}
        )
        assert await enqueue(db, key, second)
        assert not await enqueue(db, key, second)
        assert await deliver(db, key) == 0
        for scope, msg, exc in [
            (foreign, first, ValueError),
            (
                key,
                first.model_copy(update={"recipient": f[0]}),
                asyncpg.ForeignKeyViolationError,
            ),
            (
                key,
                first.model_copy(update={"artifact_id": uuid4()}),
                asyncpg.ForeignKeyViolationError,
            ),
            (
                key,
                first.model_copy(update={"correlation_id": second.correlation_id}),
                ValueError,
            ),
        ]:
            try:
                await enqueue(db, scope, msg)
            except exc:
                continue
            raise AssertionError("Invalid delivery")
        assert await enqueue(db, key, first)
        assert (
            await db.fetchval(
                "SELECT count(*) FROM team_outbox WHERE run_id=$1", key[2]
            )
            == 2
        )
        interrupted = db.transaction()
        await interrupted.start()
        assert await deliver(db, key) == 2
        await interrupted.rollback()
        assert not await db.fetchval(
            "SELECT count(*) FROM run_events WHERE run_id=$1", key[2]
        )
        async with db.transaction():
            assert await deliver(db, key) == 2
            assert await deliver(db, key) == 0
        assert not await enqueue(db, key, first)
        assert await deliver(db, key) == 0
        delivered = await db.fetch(
            "SELECT payload->>'correlation_id' AS cid FROM run_events WHERE run_id=$1 ORDER BY sequence",
            key[2],
        )
        assert [r["cid"] for r in delivered] == [
            str(first.correlation_id),
            str(second.correlation_id),
        ]
        print("Atomic outbox, duplicate and cross-project checks passed")
    finally:
        await db.close()


asyncio.run(check())
