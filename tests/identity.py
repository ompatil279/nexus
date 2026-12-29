"""Run only on a disposable database with a live API."""

import asyncio
import os
import secrets

import asyncpg
import httpx


async def expire(email):
    db = await asyncpg.connect(os.environ["DATABASE_URL"])
    try:
        row = await db.fetchrow(
            "select id,password_hash from users where email=$1", email
        )
        assert row["password_hash"].startswith("$argon2id$")
        await db.execute(
            "update sessions set expires_at=now() where user_id=$1", row["id"]
        )
    finally:
        await db.close()


body = {
    "email": f"{secrets.token_hex(8)}@example.org",
    "password": secrets.token_hex(16),
}
with httpx.Client(
    base_url="http://127.0.0.1:8000/auth/", trust_env=False, timeout=15
) as c:
    assert c.post("signup", json=body).status_code == 403
    c.headers.update({"origin": "http://127.0.0.1:3000", "x-nexus-request": "1"})
    invalid = c.post("signup", json={**body, "password": "private"})
    assert invalid.status_code == 422 and "private" not in invalid.text
    reply = c.post("signup", json=body)
    assert reply.status_code == 201, reply.text
    assert "HttpOnly" in reply.headers["set-cookie"]
    assert c.post("signup", json=body).status_code == 409
    assert (
        c.post(
            "logout", headers={"origin": "https://other.example"}, json={}
        ).status_code
        == 403
    )
    assert c.get("session").json()["email"] == body["email"]
    assert (
        c.post(
            "preferences", json={"display_name": "Nova", "focus": "research"}
        ).status_code
        == 200
    )
    saved = c.cookies["nexus_local"]
    assert c.post("logout", json={}).status_code == 200
    assert (
        c.get("session", headers={"cookie": f"nexus_local={saved}"}).status_code == 401
    )
    assert (
        c.post("login", json={**body, "password": secrets.token_hex(14)}).status_code
        == 401
    )
    assert c.post("login", json=body).status_code == 200
    assert c.get("session").json()["display_name"] == "Nova"
    asyncio.run(expire(body["email"]))
    assert c.get("session").status_code == 401
    for _ in range(5):
        reply = c.post("signup", json=body)
    assert reply.status_code == 429
print("Identity checks passed")
