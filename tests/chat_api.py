"""Run with a disposable stack and either local Ollama or the explicit fixture."""

import json
from uuid import uuid4

from dashboard import account

client = account()
client.timeout = 60
wid = client.post("create", json={"name": "Nimbus"}).json()["id"]
pid = client.post("new-project", json={"workspace_id": wid, "name": "Draft"}).json()[
    "id"
]
scope = {"workspace_id": wid, "project_id": pid}
turn = {**scope, "id": str(uuid4()), "prompt": "Write 50 short lines about cities."}
assert client.post("send", json={**turn, "model": "unknown:cloud"}).status_code == 422
with client.stream("POST", "send", json=turn) as response:
    response.raise_for_status()
    first = json.loads(next(response.iter_lines()))
    assert first["type"] == "delta", first
    assert client.post("stop", json=turn).status_code == 200
history = client.post("history", json=scope).json()["turns"]
assert len(history) == 1 and history[0]["state"] == "stopped" and history[0]["reply"]
assert client.post("send", json=turn).status_code == 409
retry = client.post("send", json={**turn, "retry": True}).raise_for_status()
assert json.loads(retry.text.splitlines()[-1])["type"] == "done"
history = client.post("history", json=scope).json()["turns"]
assert len(history) == 1 and history[0]["state"] == "complete" and history[0]["model"]
assert account().post("history", json=scope).status_code == 403
print("Chat persistence, stop, retry and isolation passed")
