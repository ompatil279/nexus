from durable import setup

c, s, _ = setup()
other, foreign, _ = setup()
file = {**s, "path": "src/main.py"}
for path in [
    "../main",
    "a//b",
    "/etc",
    "CON.txt",
    "a/.env",
    "a\\b",
    "a/./b",
    "C:/temp",
    "x.",
]:
    assert c.post("code-create", json={**s, "path": path}).status_code == 422
c.post("code-create", json=file).raise_for_status()
for path in ["src", "src/Main.py", "src/main.py/a"]:
    assert c.post("code-create", json={**s, "path": path}).status_code == 409
change = {
    **file,
    "source": "print(42)",
    "revision": 1,
    "token": None,
    "action": "draft",
}
token = c.post("code-change", json=change).raise_for_status().json()["token"]
assert c.post("code-change", json=change).status_code == 409
change["token"] = token
for action in ["code-history", "code-tree", "code-change", "code-create"]:
    assert other.post(action, json=change).status_code == 403
    assert (
        c.post(action, json={**change, "project_id": foreign["project_id"]}).status_code
        == 404
    )
assert (
    c.post(
        "code-change", json={**change, "source": "different", "action": "approve"}
    ).status_code
    == 409
)
c.post("code-change", json={**change, "action": "reject"}).raise_for_status()
assert c.post("code-history", json=file).json()[0]["source"] == ""
change["token"] = None
change["token"] = c.post("code-change", json=change).json()["token"]
approval = {**change, "action": "approve"}
assert c.post("code-change", json=approval).json()["revision"] == 2
assert c.post("code-change", json=approval).status_code == 409
assert c.post("code-change", json={**change, "token": None}).status_code == 409
assert c.post("code-tree", json=s).json()[0]["source"] == "print(42)"
print("Path bounds, project denial, stale writes, approval and rejection passed")
