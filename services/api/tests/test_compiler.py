import pytest

from nexus.compiler import compile_graph
from nexus.workflows import Graph


def flow(kinds):
    return Graph(
        version=1,
        nodes=[{"kind": k, "id": str(i), "x": 0, "y": 0} for i, k in enumerate(kinds)],
        edges=[
            {
                "source": str(i),
                "port": "accept" if k == "Review" else "out",
                "target": str(i + 1),
            }
            for i, k in enumerate(kinds[:-1])
        ],
    )


def test_pinned_order():
    f = flow(["Manual", "Agent", "Review", "Save file"])
    f.nodes.reverse()
    assert [n.id for n in compile_graph(f)] == ["0", "1", "2", "3"]
    f.edges[-1].port = "reject"
    with pytest.raises(ValueError, match="Rejection"):
        compile_graph(f)


@pytest.mark.parametrize(
    "kinds",
    [
        ["Manual"],
        ["Manual", "Agent", "Save file"],
        ["Manual", "Search"],
        ["Manual", "Condition"],
    ],
)
def test_fail_closed(kinds):
    with pytest.raises(ValueError):
        compile_graph(flow(kinds))


def test_orphan():
    graph = flow(["Manual", "Agent"])
    graph.edges = []
    with pytest.raises(ValueError, match="Connect"):
        compile_graph(graph)
