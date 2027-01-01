"""Compile immutable graphs. Refuse nodes without an installed runtime."""

from graphlib import TopologicalSorter

from .workflows import Graph, Node

approvals = {"Review", "Authorization"}
supported = {"Manual", "Agent", "LLM", "Condition", "Save file"} | approvals


def compile_graph(graph: Graph) -> list[Node]:
    order: TopologicalSorter[str] = TopologicalSorter()
    blocks = {n.id: n for n in graph.nodes}
    starts = [n for n in graph.nodes if n.kind == "Manual"]
    if len(starts) != 1 or len(blocks) < 2:
        raise ValueError("Use one Manual trigger and connect at least one action.")
    for block in graph.nodes:
        if block.kind not in supported:
            raise ValueError(f"No runtime for {block.kind}. Remove it before running.")
        incoming = [edge for edge in graph.edges if edge.target == block.id]
        if not incoming and block.kind != "Manual":
            raise ValueError("Connect every node to the trigger.")
        if block.kind == "Condition" and not block.instruction.strip():
            raise ValueError("Enter the text to look for on each Condition.")
        if block.kind in approvals and any(
            e.source == block.id and e.port == "reject" for e in graph.edges
        ):
            raise ValueError(
                "Rejection stops the run. Remove outgoing rejection edges."
            )
        if block.kind == "Save file" and (
            len(incoming) != 1 or blocks[incoming[0].source].kind not in approvals
        ):
            raise ValueError("Connect Save file directly to one approval.")
        order.add(block.id, *(edge.source for edge in incoming))
    return [blocks[key] for key in order.static_order()]
