import asyncio
import os
import secrets
from uuid import uuid4

import asyncpg
import httpx
from dashboard import account, base, headers

c = httpx.Client(base_url=base, headers=headers, trust_env=False)
credentials = {
    "email": secrets.token_hex(6) + "@example.org",
    "password": secrets.token_hex(16),
}
c.post("signup", json=credentials).raise_for_status()


def project(w):
    return {
        "workspace_id": w,
        "project_id": c.post(
            "new-project", json={"workspace_id": w, "name": "Evidence"}
        ).json()["id"],
    }


def listed(scope):
    return c.post("memories", json=scope).raise_for_status().json()["items"]


def save(scope, kind, text):
    return (
        c.post(
            "remember",
            json={**scope, "kind": kind, "consent": True, "content": text, "days": 1},
        )
        .raise_for_status()
        .json()["id"]
    )


async def expire(mid):
    db = await asyncpg.connect(os.environ["DATABASE_URL"])
    await db.execute(
        "UPDATE memories SET expires_at=now()-interval '1 minute' WHERE id=$1", mid
    )
    await db.close()


for label in ("A", "B"):
    w = c.post("create", json={"name": label}).json()["id"]
    scope = project(w)
    other = project(w)
    assert not listed(scope)
    assert (
        c.post(
            "remember",
            json={
                **scope,
                "kind": "preference",
                "consent": False,
                "content": "no",
                "days": 1,
            },
        ).status_code
        == 422
    )
    key = save(scope, "preference", "Use Indian rupees")
    save(scope, "session", "Temporary")
    note = save(scope, "project", "Private")
    assert len(listed(scope)) == 3 and len(listed(other)) == 1
    assert account().post("memories", json=scope).status_code == 403
    asyncio.run(expire(note))
    assert len(listed(scope)) == 2
    c.post("logout").raise_for_status()
    c.post("login", json=credentials).raise_for_status()
    assert [n["content"] for n in listed(scope)] == ["Use Indian rupees"]
    for chosen, expected in [({}, "absent"), ({key: 1}, "selected")]:
        turn = {
            **scope,
            "id": str(uuid4()),
            "prompt": "Check selected context",
            "memories": chosen,
        }
        assert expected in c.post("send", json=turn).raise_for_status().text
    revision = {**scope, "id": key, "revision": 1}
    c.post(
        "correct-memory", json={**revision, "content": "Use INR", "consent": True}
    ).raise_for_status()
    assert c.post("forget", json=revision).status_code == 409
    assert listed(other)[0]["content"] == "Use INR"
    c.post("forget", json={**revision, "revision": 2}).raise_for_status()
    assert not listed(scope) and not listed(other)
    assert (
        c.post(
            "send",
            json={
                **scope,
                "memories": {key: 2},
                "id": str(uuid4()),
                "prompt": "Recall my preference",
            },
        ).status_code
        == 409
    )
    save(scope, "semantic", "Scoped fact")
    assert not listed(other)
    for kind in ("episodic", "procedural", "organization"):
        save(scope, kind, kind)
    assert [n["kind"] for n in listed(other)] == ["organization"]
print(
    "Explicit consent, relogin, correction, forgotten revision, expiry and two workspace boundaries passed"
)
