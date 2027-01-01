"""Transactional checkpoints and a retryable Temporal dispatch loop."""

import asyncio
import json
from typing import Any
from uuid import UUID

import asyncpg
from temporalio import activity
from temporalio.client import Client
from temporalio.common import WorkflowIDReusePolicy
from temporalio.exceptions import WorkflowAlreadyStartedError
from temporalio.worker import Worker

from .compiler import approvals, compile_graph
from .definitions import Definition
from .durable import Execution
from .health import Settings
from .orchestration import local
from .planning import Task
from .scheduler import tick
from .workflows import Graph, Node

queue = "nexus-workflows"


async def connect() -> Any:
    return await asyncpg.connect(Settings().database_url.get_secret_value(), timeout=5)  # type: ignore[call-arg]


async def agent(step: Node, inputs: dict[str, str], model: str) -> str:
    task = Task(
        key="T01",
        needs=[],
        title=step.instruction.strip()[:240] or "Prepare a concise draft",
        owner="Project Manager Agent",
        output="Plain text draft",
        criteria="Use the supplied context and identify assumptions.",
    )
    definition = Definition(
        name="Workflow assistant",
        role=task.owner,
        instructions="Prepare a bounded local draft for human review.",
        model=model,
    )
    return await local(
        step.instruction or "Review the supplied material", task, inputs, definition
    )


async def advance_locked(db: Any, rid: UUID) -> str:
    row = await db.fetchrow(
        """SELECT e.*,r.graph FROM executions e JOIN workflow_revisions r USING(workspace_id,project_id,revision)
        WHERE e.id=$1 FOR UPDATE OF e""",
        rid,
    )
    if not row or row["status"] in ("completed", "rejected", "failed"):
        return str(row["status"]) if row else "failed"
    graph = Graph.model_validate_json(row["graph"])
    outputs = json.loads(row["outputs"])

    async def record(status: str, pending: str | None = None) -> str:
        await db.execute(
            "UPDATE executions SET status=$2,pending=$3,outputs=$4 WHERE id=$1",
            rid,
            status,
            pending,
            json.dumps(outputs),
        )
        return status

    if not await db.fetchval(
        """SELECT 1 FROM memberships m JOIN workspaces w USING(organization_id)
       WHERE w.id=$1 AND m.user_id=$2 AND m.role IN ('owner','admin') FOR SHARE OF m""",
        row["workspace_id"],
        row["owner_id"],
    ):
        return await record("failed")
    for step in compile_graph(graph):
        if step.id in outputs:
            continue
        inputs = {
            e.source: outputs[e.source]["text"]
            for e in graph.edges
            if e.target == step.id and outputs[e.source]["port"] == e.port
        }
        text = "\n".join(inputs.values())[:16000]
        port = "out"
        if step.kind == "Manual":
            text = step.instruction or "Manual start"
        elif not inputs:
            port = "skipped"
        elif step.kind in ("Agent", "LLM"):
            text = await agent(step, inputs, row["model"])
        elif step.kind == "Condition":
            port = (
                "yes"
                if step.instruction.strip().casefold() in text.casefold()
                else "no"
            )
        elif step.kind in approvals:
            vote = await db.fetchval(
                "SELECT approved FROM execution_votes WHERE execution_id=$1 AND node=$2",
                rid,
                step.id,
            )
            if vote is None:
                await db.execute(
                    "UPDATE executions SET preview=$2 WHERE id=$1", rid, text
                )
                return await record("waiting", step.id)
            if not vote:
                return await record("rejected")
            port = "accept"
        elif step.kind == "Save file":
            await db.execute(
                "INSERT INTO execution_files VALUES ($1,$2,$3) ON CONFLICT DO NOTHING",
                rid,
                step.id,
                text,
            )
        else:
            return await record("failed")
        outputs[step.id] = {"kind": step.kind, "port": port, "text": text[:16000]}
        return await record("running")
    return await record("completed")


@activity.defn
async def advance(key: str) -> str:
    db = await connect()
    try:
        async with db.transaction():
            return await advance_locked(db, UUID(key))
    finally:
        await db.close()


@activity.defn
async def fail_execution(key: str) -> None:
    db = await connect()
    try:
        await db.execute(
            "UPDATE executions SET status='failed',pending=NULL WHERE id=$1 AND status IN ('queued','waiting','running')",
            UUID(key),
        )
    finally:
        await db.close()


async def dispatch(client: Client, db: Any) -> None:
    for row in await db.fetch(
        "SELECT id FROM executions WHERE NOT dispatched ORDER BY created_at LIMIT 10"
    ):
        key = str(row["id"])
        try:
            await client.start_workflow(
                Execution.run,
                key,
                id=f"nexus-{key}",
                task_queue=queue,
                id_reuse_policy=WorkflowIDReusePolicy.REJECT_DUPLICATE,
            )
        except WorkflowAlreadyStartedError:
            pass
        await db.execute("UPDATE executions SET dispatched=true WHERE id=$1", row["id"])


async def main() -> None:
    client = await Client.connect("127.0.0.1:7233")
    async with Worker(
        client,
        task_queue=queue,
        workflows=[Execution],
        activities=[advance, fail_execution],
    ):
        db = await connect()
        try:
            while True:
                for _ in range(10):
                    if not await tick(db):
                        break
                await dispatch(client, db)
                await asyncio.sleep(1)
        finally:
            await db.close()


if __name__ == "__main__":
    asyncio.run(main())
