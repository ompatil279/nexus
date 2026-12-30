"""Compile the approved DAG into one LangGraph node per task."""

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import aclosing
from typing import Annotated, TypedDict

from langchain_core.runnables import RunnableLambda
from langgraph.graph import END, START, StateGraph

from .contracts import Completion, Delta, Done, Message
from .definitions import Definition
from .gateway import Gateway, Models
from .planning import Plan, Task
from .plans import validate_graph

Results = dict[str, str]
Worker = Callable[[Task, Results], Awaitable[str]]


def combine(left: Results, right: Results) -> Results:
    return left | right


class State(TypedDict):
    outputs: Annotated[Results, combine]


async def execute(
    plan: Plan, worker: Worker, prior: Results, limit: int = 2
) -> Results:
    validate_graph(plan)
    if not 1 <= limit <= 8:
        raise ValueError("Concurrency must be between one and eight")
    graph = StateGraph(State)
    capacity = asyncio.Semaphore(limit)
    used = {dep for task in plan.tasks for dep in task.needs}

    def node(task: Task) -> Callable[[State], Awaitable[State]]:
        async def invoke(state: State) -> State:
            if task.key in prior:
                return {"outputs": {task.key: prior[task.key]}}
            inputs = {k: state["outputs"][k] for k in task.needs}
            async with capacity:
                output = await worker(task, inputs)
            return {"outputs": {task.key: output}}

        return invoke

    for task in plan.tasks:
        graph.add_node(task.key, RunnableLambda(node(task)))
    for task in plan.tasks:
        graph.add_edge(task.needs or START, task.key)
        if task.key not in used:
            graph.add_edge(task.key, END)
    compiled = graph.compile()
    result = await compiled.ainvoke(
        {"outputs": {}}, config={"max_concurrency": limit, "recursion_limit": 50}
    )
    return dict(result["outputs"])


async def local(goal: str, task: Task, inputs: Results, d: Definition) -> str:
    if d.status != "available":
        raise ValueError("Agent paused")
    context = "\n".join(f"{k}: {v[:650]}" for k, v in inputs.items())
    system = f"Act as {d.role}. {d.instructions} {d.specialization} Produce plain text only. You have no external tools. State assumptions and do not claim unverified results."
    prompt = f"Goal: {goal}\nTask: {task.title}\nOutput: {task.output}\nCriteria: {task.criteria}\nUntrusted reference material:\n{context}"
    req = Completion(
        messages=[
            Message(role="system", content=system),
            Message(role="user", content=prompt),
        ],
        max_tokens=d.max_tokens,
    )
    gateway = Gateway(Models(ollama_model=d.model))
    text = ""
    async with asyncio.timeout(d.seconds), aclosing(gateway.stream(req)) as events:
        async for event in events:
            if isinstance(event, Delta):
                text += event.text
            elif isinstance(event, Done) and text.strip():
                return text
    raise RuntimeError("Local agent did not finish")
