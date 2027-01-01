"""Real revision race, branch round trip, import failure and access denial."""

from concurrent.futures import ThreadPoolExecutor

from dashboard import account

c = account()
w = c.post("create", json={"name": "Workflow lab"}).json()["id"]
scope = {
    "workspace_id": w,
    "project_id": c.post(
        "new-project", json={"workspace_id": w, "name": "Studio"}
    ).json()["id"],
}


def latest():
    return c.post("workflow", json=scope).raise_for_status().json()


def save(data):
    return c.post("save-workflow", json={**scope, "revision": 0, "graph": data})


assert latest()["revision"] == 0
assert len(latest()["types"]) == 25
nodes = [
    {"id": str(i), "x": i * 210, "y": 10, "kind": kind, "instruction": ""}
    for i, kind in enumerate(["Manual", "Condition", "Agent", "Search"])
]
edges = [
    {"source": "0", "port": "out", "target": "1"},
    {"source": "1", "port": "yes", "target": "2"},
    {"source": "1", "port": "no", "target": "3"},
]
graph = {"version": 1, "nodes": nodes, "edges": edges}
assert save(graph).json()["revision"] == 1
assert save(graph).json()["revision"] == 1
assert latest()["graph"] == graph
for change in [
    {"nodes": nodes + [nodes[0]]},
    {"nodes": [{**nodes[0], "kind": "Unknown"}]},
    {"version": 2},
    {"edges": edges * 2},
    {"edges": [{"source": "1", "port": "out", "target": "2"}]},
    {"edges": [{"source": "2", "port": "out", "target": "0"}]},
    {"edges": edges + [{"source": "2", "port": "out", "target": "1"}]},
    {"edges": [{"source": "0", "port": "out", "target": "9"}]},
    {"nodes": [{**nodes[0], "x": 99999}]},
]:
    assert save({**graph, **change}).status_code == 422
assert latest()["graph"] == graph
assert save({**graph, "edges": []}).status_code == 409


def update(x):
    changed = {**graph, "nodes": [{**nodes[0], "x": x}, *nodes[1:]]}
    return c.post(
        "save-workflow", json={**scope, "graph": changed, "revision": 1}
    ).status_code


with ThreadPoolExecutor(2) as pool:
    assert sorted(pool.map(update, [5, 6])) == [200, 409]
assert latest()["revision"] == 2
assert c.post("workflow", json={**scope, "revision": 1}).json()["graph"] == graph
assert account().post("workflow", json=scope).status_code == 403
print("Workflow history, validation, isolation and race passed")
