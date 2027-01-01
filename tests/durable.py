"""Requires a disposable Temporal server at loopback:7233 and the model fixture."""

import subprocess
import sys
import time

from dashboard import account


def worker():
    return subprocess.Popen([sys.executable, "-m", "nexus.execution_worker"])


def setup():
    c = account()
    wid = c.post("create", json={"name": "Editorial"}).json()["id"]
    pid = c.post(
        "new-project", json={"workspace_id": wid, "name": "Release notes"}
    ).json()["id"]
    scope = {"workspace_id": wid, "project_id": pid}
    kinds = ["Manual", "Agent", "Review", "Save file"]
    graph = {
        "version": 1,
        "nodes": [
            {
                "id": str(i),
                "kind": kind,
                "x": i * 235,
                "y": 0,
                "instruction": [
                    "Release notes",
                    "Draft release notes",
                    "Review the draft",
                    "Archive",
                ][i],
            }
            for i, kind in enumerate(kinds)
        ],
        "edges": [
            {
                "source": str(i),
                "port": "accept" if i == 2 else "out",
                "target": str(i + 1),
            }
            for i in range(3)
        ],
    }
    c.post(
        "save-workflow", json={**scope, "revision": 0, "graph": graph}
    ).raise_for_status()
    return c, scope, graph


if __name__ == "__main__":
    c, scope, graph = setup()
    proc = worker()

    def until(state):
        for _ in range(120):
            assert proc.poll() is None
            row = c.post("executions", json=scope).raise_for_status().json()[0]
            if row["status"] == state:
                return row
            time.sleep(0.5)
        raise AssertionError(row["status"])

    try:
        start = {**scope, "revision": 1}
        c.post("execute-workflow", json=start).raise_for_status()
        assert c.post("execute-workflow", json=start).status_code == 409
        row = until("waiting")
        assert row["pending"] == "2" and not row["files"]
        assert "Fixture" in row["outputs"]["1"]["text"]
        proc.kill()
        proc.wait()
        graph["nodes"][0]["instruction"] = "Modified after starting"
        c.post(
            "save-workflow", json={**scope, "revision": 1, "graph": graph}
        ).raise_for_status()
        vote = {**scope, "execution_id": row["id"], "approved": False, "node": "2"}
        assert account().post("vote", json=vote).status_code == 403
        c.post("vote", json=vote).raise_for_status()
        assert c.post("vote", json={**vote, "approved": True}).status_code == 409
        proc = worker()
        rejected = until("rejected")
        assert (
            rejected["revision"] == 1
            and rejected["outputs"] == row["outputs"]
            and not rejected["files"]
        )
        c.post("execute-workflow", json=start).raise_for_status()
        next_run = until("waiting")
        c.post(
            "vote", json={**vote, "execution_id": next_run["id"], "approved": True}
        ).raise_for_status()
        done = until("completed")
        assert done["files"] == ["3"]
        assert done["outputs"]["0"]["text"] == "Release notes"
        assert done["outputs"]["3"]["text"] == row["outputs"]["1"]["text"]
        print(
            "Real Temporal restart, rejection without writes and approved checkpoint passed"
        )
    finally:
        proc.terminate()
        proc.wait()
