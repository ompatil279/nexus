import asyncio
import hashlib
import secrets
from collections.abc import AsyncIterator
from typing import Annotated, Any, Literal

import asyncpg
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field, SecretStr, StringConstraints
from redis.asyncio import Redis
from redis.exceptions import RedisError

from . import (
    agents,
    chat,
    claims,
    decks,
    documents,
    executions,
    experiments,
    exports,
    hub,
    jobs,
    market,
    memory,
    notebooks,
    plans,
    publications,
    retrieval,
    runs,
    scenarios,
    schedules,
    studio,
    vault,
    workflows,
    workspaces,
)
from .health import Settings

hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_urlsafe(32))
lifetime = 28800


class Credentials(BaseModel):
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=128)


class Preferences(BaseModel):
    display_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)
    ]
    focus: Literal["research", "engineering", "operations"]


def digest(value: str) -> bytes:
    return hashlib.sha256(value.encode()).digest()


def verify(stored: str, raw: str) -> bool:
    try:
        return hasher.verify(stored, raw)
    except VerificationError:
        return False


def routes(settings: Settings) -> APIRouter:
    secure = settings.web_origin.startswith("https://")
    if not secure and settings.web_origin not in {
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    }:
        raise ValueError("Use HTTPS outside local development")
    cookie = "__Host-nexus" if secure else "nexus_local"
    slots = asyncio.Semaphore(3)

    async def guard(request: Request, response: Response) -> None:
        response.headers["Cache-Control"] = "no-store"
        if request.method != "GET" and (
            request.headers.get("origin") != settings.web_origin
            or request.headers.get("x-nexus-request") != "1"
        ):
            raise HTTPException(403, "Invalid request origin")

    router = APIRouter(prefix="/auth", dependencies=[Depends(guard)])

    async def database() -> AsyncIterator[Any]:
        db = await asyncpg.connect(
            settings.database_url.get_secret_value(), timeout=3, command_timeout=5
        )
        try:
            yield db
        finally:
            await db.close()

    async def limit(email: str) -> None:
        try:
            async with Redis.from_url(
                settings.redis_url.get_secret_value(), socket_timeout=2
            ) as client:
                for key, maximum in [("global", 120), (digest(email).hex(), 8)]:
                    count = await client.eval(
                        "local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],60) end; return n",
                        1,
                        f"nexus:auth:{key}",
                    )
                    if count > maximum:
                        raise HTTPException(
                            429,
                            "Try again in one minute",
                            headers={"Retry-After": "60"},
                        )
        except RedisError:
            raise HTTPException(503, "Sign-in temporarily unavailable") from None

    async def identity(
        request: Request, db: Annotated[Any, Depends(database)]
    ) -> dict[str, Any]:
        row = await db.fetchrow(
            "SELECT u.id,u.email,u.display_name,u.focus FROM users u JOIN sessions s ON u.id=s.user_id WHERE digest=$1 AND expires_at>now()",
            digest(request.cookies.get(cookie, "")),
        )
        if not row:
            raise HTTPException(401, "Sign in to continue")
        request.state.session_digest = digest(request.cookies.get(cookie, ""))
        return dict(row)

    async def issue(
        db: Any, user_id: Any, request: Request, response: Response
    ) -> None:
        raw = secrets.token_urlsafe(32)
        await db.execute("DELETE FROM memories WHERE expires_at <= now()")
        await db.execute(
            "DELETE FROM sessions WHERE digest=$1 OR expires_at<=now()",
            digest(request.cookies.get(cookie, "")),
        )
        await db.execute(
            "INSERT INTO sessions VALUES ($1,$2,now()+make_interval(secs=>$3))",
            digest(raw),
            user_id,
            lifetime,
        )
        response.set_cookie(
            cookie,
            raw,
            max_age=lifetime,
            secure=secure,
            httponly=True,
            samesite="lax",
            path="/",
        )

    @router.post("/signup", status_code=201)
    async def signup(
        body: Credentials,
        request: Request,
        response: Response,
        db: Annotated[Any, Depends(database)],
    ) -> dict[str, bool]:
        email = body.email.lower()
        await limit(email)
        async with slots:
            hashed = await asyncio.to_thread(
                hasher.hash, body.password.get_secret_value()
            )
        async with db.transaction():
            uid = await db.fetchval(
                "INSERT INTO users(email,password_hash) VALUES ($1,$2) ON CONFLICT DO NOTHING RETURNING id",
                email,
                hashed,
            )
            if not uid:
                raise HTTPException(409, "Account unavailable. Try signing in.")
            await issue(db, uid, request, response)
        return {"signed_in": True}

    @router.post("/login")
    async def login(
        body: Credentials,
        request: Request,
        response: Response,
        db: Annotated[Any, Depends(database)],
    ) -> dict[str, bool]:
        email = body.email.lower()
        await limit(email)
        user = await db.fetchrow(
            "SELECT id,password_hash FROM users WHERE email=$1", email
        )
        async with slots:
            valid = await asyncio.to_thread(
                verify,
                user["password_hash"] if user else dummy,
                body.password.get_secret_value(),
            )
        if not valid or not user:
            raise HTTPException(401, "Invalid email or password")
        async with db.transaction():
            await issue(db, user["id"], request, response)
        return {"signed_in": True}

    @router.get("/session")
    async def session(
        user: Annotated[dict[str, Any], Depends(identity)],
    ) -> dict[str, Any]:
        return user

    @router.post("/preferences")
    async def preferences(
        body: Preferences,
        user: Annotated[dict[str, Any], Depends(identity)],
        db: Annotated[Any, Depends(database)],
    ) -> dict[str, bool]:
        await db.execute(
            "UPDATE users SET display_name=$1,focus=$2 WHERE id=$3",
            body.display_name,
            body.focus,
            user["id"],
        )
        return {"saved": True}

    @router.post("/logout")
    async def logout(
        request: Request, response: Response, db: Annotated[Any, Depends(database)]
    ) -> dict[str, bool]:
        await db.execute(
            "DELETE FROM sessions WHERE digest=$1",
            digest(request.cookies.get(cookie, "")),
        )
        response.delete_cookie(
            cookie, path="/", secure=secure, httponly=True, samesite="lax"
        )
        return {"signed_out": True}

    workspaces.routes(router, identity, database)
    chat.routes(router, identity, database)
    agents.routes(router, identity, database)
    plans.routes(router, identity, database)
    runs.routes(router, identity, database)
    vault.routes(router, identity, database)
    memory.routes(router, identity, database)
    notebooks.routes(router, identity, database)
    claims.routes(router, identity, database)
    documents.routes(router, identity, database)
    decks.routes(router, identity, database)
    studio.routes(router, identity, database)
    market.routes(router, identity, database)
    hub.routes(router, identity, database)
    publications.routes(router, identity, database)
    jobs.routes(router, identity, database)
    experiments.routes(router, identity, database)
    exports.routes(router, identity, database)
    scenarios.routes(router, identity, database)
    executions.routes(router, identity, database)
    schedules.routes(router, identity, database)
    workflows.routes(router, identity, database)
    retrieval.routes(router, identity, database)
    return router
