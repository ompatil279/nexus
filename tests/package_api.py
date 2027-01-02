from dashboard import account
from durable import setup


def sample():
    c, s, _ = setup()
    wid = {"workspace_id": s["workspace_id"]}
    body = {**wid, "version": 1, "role": "Research Analyst", "tools": ["document.read"]}
    return c, wid, body


if __name__ == "__main__":
    c, wid, p = sample()
    for denied in [
        {"instructions": "private text"},
        {"tools": ["shell"]},
        {"token": "fixture"},
        {"version": 0},
    ]:
        assert c.post("package-release", json={**p, **denied}).status_code == 422
    assert account().post("market", json=wid).status_code == 403
    c.post("package-release", json=p).raise_for_status()
    assert c.post("package-release", json=p).status_code == 409
    assert c.post("package-release", json={**p, "version": 2}).status_code == 409
    c.post(
        "package-release", json={**p, "version": 2, "memory": "project"}
    ).raise_for_status()
    data = c.post("market", json=wid).raise_for_status().json()
    assert [r["version"] for r in data["packages"]] == [2, 1]
    assert data["packages"][0]["manifest"]["permissions"] == [
        "document.read",
        "memory.project",
    ]
    assert "model" not in data["packages"][0]["manifest"]
    print(
        "Private manifests, version order, tool validation and extra-field denial passed"
    )
