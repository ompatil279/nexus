"""Server-authoritative workflow types and optimistic, append-only saves."""

import json
from collections.abc import Callable
from graphlib import CycleError, TopologicalSorter
from typing import Annotated, Any, Self

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from .plans import scope
from .workspaces import Project, access


def palette() -> dict[str, dict[str, Any]]:
    result = {}

    def add(
        group: str, kinds: str, inputs: str, output: str, ports: str = "out"
    ) -> None:
        for kind in kinds.split("|"):
            result[kind] = {
                "group": group,
                "inputs": inputs.split(),
                "output": output,
                "ports": ports.split(),
            }

    add("Triggers", "Manual|Schedule|Webhook", "", "event")
    add("AI", "LLM|Agent", "event text data document", "text")
    add("AI", "Classifier", "text data", "data")
    add("Logic", "Condition", "event text data", "event", "yes no")
    add("Logic", "Switch", "text data", "event", "a b other")
    add("Logic", "Loop", "data", "event", "item done")
    add("Data", "CSV|JSON|Database", "event text data", "data")
    add("Research", "Search|Webpage reader", "event text", "text")
    add("Documents", "PDF|Word|Excel", "text data", "document")
    add("Communication", "Email draft|Notification", "event text document", "text")
    add("Development", "Code generation", "event text", "code")
    add("Development", "Test execution", "code", "data")
    add(
        "Approval",
        "Review|Authorization",
        "text data code document",
        "event",
        "accept reject",
    )
    add("Storage", "Save file", "event document text data code", "event")
    add("Storage", "Retrieve document", "event text", "document")
    return result


types = palette()


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


Key = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]{1,50}$")]


class Node(Strict):
    id: Key
    kind: str = Field(max_length=40)
    x: float = Field(ge=-20000, le=20000, allow_inf_nan=False)
    y: float = Field(ge=-20000, le=20000, allow_inf_nan=False)
    instruction: str = Field(default="", max_length=500, pattern=r"^[^\x00]*$")


class Edge(Strict):
    source: Key
    port: Key
    target: Key


class Graph(Strict):
    version: int = Field(ge=1, le=1)
    nodes: list[Node] = Field(max_length=100)
    edges: list[Edge] = Field(max_length=200)

    @model_validator(mode="after")
    def validate_graph(self) -> Self:
        ids = {n.id: n.kind for n in self.nodes}
        if len(ids) != len(self.nodes) or any(k not in types for k in ids.values()):
            raise ValueError("Duplicate ID or unknown type")
        seen = set()
        order: TopologicalSorter[str] = TopologicalSorter()
        for edge in self.edges:
            link = edge.source, edge.port, edge.target
            if link in seen or edge.source not in ids or edge.target not in ids:
                raise ValueError("Duplicate or missing endpoint")
            seen.add(link)
            source = types[ids[edge.source]]
            if (
                edge.port not in source["ports"]
                or source["output"] not in types[ids[edge.target]]["inputs"]
            ):
                raise ValueError("Incompatible ports")
            order.add(edge.target, edge.source)
        try:
            order.prepare()
        except CycleError as exc:
            raise ValueError("Use a Loop node for repetition") from exc
        return self


class Draft(Project):
    graph: Graph
    revision: int = Field(ge=0, strict=True)


class Read(Project):
    revision: int | None = Field(None, ge=1, le=2147483647, strict=True)


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    @router.post("/workflow")
    async def read(body: Read, user: User, db: Db) -> dict[str, Any]:
        key = await scope(db, body, user["id"])
        latest = (
            await db.fetchval(
                "SELECT max(revision) FROM workflow_revisions WHERE workspace_id=$1 AND project_id=$2",
                *key,
            )
            or 0
        )
        version = body.revision or latest
        graph = await db.fetchval(
            "SELECT graph FROM workflow_revisions WHERE workspace_id=$1 AND project_id=$2 AND revision=$3",
            *key,
            version,
        )
        if version and not graph:
            raise HTTPException(404, "Revision unavailable")
        return {
            "revision": version,
            "latest": latest,
            "editable": (await access(db, body.workspace_id, user["id"]))["role"]
            != "member",
            "types": types,
            "graph": json.loads(graph)
            if graph
            else {"version": 1, "nodes": [], "edges": []},
        }

    @router.post("/validate-workflow")
    async def validate(body: Draft, user: User, db: Db) -> Graph:
        await scope(db, body, user["id"], True)
        return body.graph

    @router.post("/save-workflow")
    async def save(body: Draft, user: User, db: Db) -> dict[str, int]:
        async with db.transaction():
            key = await scope(db, body, user["id"], True)
            row = await db.fetchrow(
                "SELECT revision,graph FROM workflow_revisions WHERE workspace_id=$1 AND project_id=$2 ORDER BY revision DESC LIMIT 1",
                *key,
            )
            revision = row["revision"] if row else 0
            if row and json.loads(row["graph"]) == body.graph.model_dump():
                return {"revision": revision}
            if body.revision != revision:
                raise HTTPException(
                    409, "Newer revision exists. Export your edits before reloading."
                )
            await db.execute(
                "INSERT INTO workflow_revisions(workspace_id,project_id,revision,author,graph) VALUES ($1,$2,$3,$4,$5)",
                *key,
                revision + 1,
                user["id"],
                body.graph.model_dump_json(),
            )
            return {"revision": revision + 1}
