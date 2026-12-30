import asyncio
import os
import secrets

import asyncpg
import httpx


def account():
    c = httpx.Client(
        base_url="http://127.0.0.1:8000/auth/",
        headers={"origin": "http://127.0.0.1:3000", "x-nexus-request": "1"},
        trust_env=False,
        timeout=15,
    )
    assert (
        c.post(
            "signup",
            json={
                "email": secrets.token_hex(6) + "@example.org",
                "password": secrets.token_hex(16),
            },
        ).status_code
        == 201
    )
    return c, c.get("session").json()


async def expire(org):
    db = await asyncpg.connect(os.environ["DATABASE_URL"])
    await db.execute(
        "update invitations set expires_at=now() where organization_id=$1", org
    )
    await db.close()


owner, a = account()
member, b = account()
other, c = account()
wid = owner.post("create", json={"name": "A"}).raise_for_status().json()["id"]
scope = {"workspace_id": wid}
org = owner.get("workspaces").json()[0]["organization_id"]
assert member.get("workspaces").json() == []
assert member.post("members", json=scope).status_code == 403
assert (
    owner.post(
        "change", json={**scope, "user_id": a["id"], "role": "remove"}
    ).status_code
    == 409
)
invite = {**scope, "email": b["email"], "role": "member"}
token = owner.post("invite", json=invite).raise_for_status().json()
assert other.post("join", json=token).status_code == 403
asyncio.run(expire(org))
assert member.post("join", json=token).status_code == 403
token = owner.post("invite", json=invite).raise_for_status().json()
assert member.post("join", json=token).status_code == 200
assert member.post("join", json=token).status_code == 403
assert len(member.post("members", json=scope).json()) == 2
create = {"organization_id": org, "name": "Research"}
assert member.post("create", json=create).status_code == 403
target = {**scope, "user_id": b["id"]}
assert member.post("change", json={**target, "role": "owner"}).status_code == 403
assert owner.post("change", json={**target, "role": "admin"}).status_code == 200
assert member.post("create", json=create).status_code == 200
assert member.post("invite", json={**invite, "role": "admin"}).status_code == 403
assert owner.post("change", json={**target, "role": "remove"}).status_code == 200
assert member.post("members", json=scope).status_code == 403
print("Tenant checks passed")
