import hashlib
import secrets
from collections.abc import Callable
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field, StringConstraints

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]


class Create(BaseModel):
    name: Name
    organization_id: UUID | None = None


class Workspace(BaseModel):
    workspace_id: UUID


class Search(Workspace):
    query: str = Field(max_length=120)


class Project(Workspace):
    project_id: UUID


class Invite(Workspace):
    email: EmailStr
    role: Literal["admin", "member"]


class Join(BaseModel):
    code: str = Field(min_length=32, max_length=100)


class Change(Workspace):
    user_id: UUID
    role: Literal["owner", "admin", "member", "remove"]


async def access(db: Any, wid: UUID, uid: UUID) -> Any:
    row = await db.fetchrow(
        """SELECT w.organization_id,w.name,m.role FROM workspaces w JOIN memberships m ON m.organization_id=w.organization_id WHERE w.id=$1 AND m.user_id=$2""",
        wid,
        uid,
    )
    if not row:
        raise HTTPException(403, "Workspace access denied")
    return row


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    @router.get("/workspaces")
    async def listing(user: User, db: Db) -> list[dict[str, Any]]:
        rows = await db.fetch(
            """SELECT w.id,w.name,w.organization_id,o.name AS organization,m.role FROM workspaces w JOIN organizations o ON o.id=w.organization_id JOIN memberships m ON m.organization_id=o.id WHERE m.user_id=$1 ORDER BY o.name,w.name,w.id""",
            user["id"],
        )
        return [dict(row) for row in rows]

    @router.post("/create")
    async def create(body: Create, user: User, db: Db) -> dict[str, Any]:
        async with db.transaction():
            org = body.organization_id
            if org is None:
                org = await db.fetchval(
                    "INSERT INTO organizations(name) VALUES($1) RETURNING id", body.name
                )
                await db.execute(
                    "INSERT INTO memberships VALUES($1,$2,'owner')", org, user["id"]
                )
            elif not await db.fetchval(
                "SELECT 1 FROM memberships WHERE organization_id=$1 AND user_id=$2 AND role IN ('admin','owner') FOR SHARE",
                org,
                user["id"],
            ):
                raise HTTPException(403, "Administrator required")
            wid = await db.fetchval(
                "INSERT INTO workspaces(organization_id,name) VALUES($1,$2) ON CONFLICT DO NOTHING RETURNING id",
                org,
                body.name if body.organization_id else "General",
            )
            if not wid:
                raise HTTPException(409, "Workspace name already used")
            return {"id": wid}

    @router.post("/members")
    async def members(body: Workspace, user: User, db: Db) -> list[dict[str, Any]]:
        row = await access(db, body.workspace_id, user["id"])
        rows = await db.fetch(
            """SELECT m.user_id,coalesce(u.display_name,'New member') AS name,m.role FROM memberships m JOIN users u ON m.user_id=u.id WHERE m.organization_id=$1 ORDER BY name,m.user_id""",
            row["organization_id"],
        )
        return [dict(item) for item in rows]

    @router.post("/change")
    async def change(body: Change, user: User, db: Db) -> dict[str, bool]:
        async with db.transaction():
            org = await db.fetchval(
                "SELECT o.id FROM organizations o JOIN workspaces w ON w.organization_id=o.id WHERE w.id=$1 FOR UPDATE OF o",
                body.workspace_id,
            )
            row = await access(db, body.workspace_id, user["id"])
            if row["role"] != "owner":
                raise HTTPException(403, "Only owners can change roles")
            old = await db.fetchval(
                "SELECT role FROM memberships WHERE organization_id=$1 AND user_id=$2",
                org,
                body.user_id,
            )
            if not old:
                raise HTTPException(404, "Member unavailable")
            if (
                old == "owner"
                and body.role != "owner"
                and await db.fetchval(
                    "SELECT count(*) FROM memberships WHERE organization_id=$1 AND role='owner'",
                    org,
                )
                == 1
            ):
                raise HTTPException(409, "Keep at least one owner")
            if body.role == "remove":
                await db.execute(
                    "DELETE FROM memberships WHERE organization_id=$1 AND user_id=$2",
                    org,
                    body.user_id,
                )
            else:
                await db.execute(
                    "UPDATE memberships SET role=$3 WHERE organization_id=$1 AND user_id=$2",
                    org,
                    body.user_id,
                    body.role,
                )
            await db.execute(
                "DELETE FROM invitations WHERE organization_id=$1 AND issuer=$2",
                org,
                body.user_id,
            )
        return {"changed": True}

    @router.post("/invite")
    async def invite(body: Invite, user: User, db: Db) -> dict[str, str]:
        async with db.transaction():
            row = await access(db, body.workspace_id, user["id"])
            org = row["organization_id"]
            role = await db.fetchval(
                "SELECT role FROM memberships WHERE organization_id=$1 AND user_id=$2 FOR SHARE",
                org,
                user["id"],
            )
            if role != "owner" and not (role == "admin" and body.role == "member"):
                raise HTTPException(403, "Invitation role denied")
            code = secrets.token_urlsafe(32)
            await db.execute(
                "INSERT INTO invitations(digest,organization_id,email,role,issuer) VALUES($1,$2,$3,$4,$5)",
                hashlib.sha256(code.encode()).digest(),
                org,
                body.email.lower(),
                body.role,
                user["id"],
            )
            return {"code": code}

    @router.post("/join")
    async def join(body: Join, user: User, db: Db) -> dict[str, Any]:
        async with db.transaction():
            row = await db.fetchrow(
                "DELETE FROM invitations WHERE digest=$1 AND email=$2 AND expires_at>now() RETURNING organization_id,role",
                hashlib.sha256(body.code.encode()).digest(),
                user["email"],
            )
            if not row:
                raise HTTPException(403, "Invite invalid or expired")
            org = row["organization_id"]
            await db.execute(
                "INSERT INTO memberships VALUES($1,$2,$3) ON CONFLICT DO NOTHING",
                org,
                user["id"],
                row["role"],
            )
            return {
                "id": await db.fetchval(
                    "SELECT id FROM workspaces WHERE organization_id=$1 ORDER BY name LIMIT 1",
                    org,
                )
            }

    @router.post("/dashboard")
    async def dashboard(body: Workspace, user: User, db: Db) -> dict[str, Any]:
        wid = body.workspace_id
        async with db.transaction(isolation="repeatable_read", readonly=True):
            await access(db, wid, user["id"])
            totals = await db.fetchrow(
                """
              SELECT (SELECT count(*) FROM projects WHERE workspace_id=$1) projects,
                     (SELECT count(*) FROM agents WHERE workspace_id=$1) agents,
                     (SELECT count(*) FROM artifacts WHERE workspace_id=$1) artifacts,
                     (SELECT count(*) FROM run_events WHERE workspace_id=$1) events,
                     count(*) tasks, count(*) FILTER(WHERE status='completed') completed
              FROM tasks WHERE workspace_id=$1""",
                wid,
            )
            runs = await db.fetch(
                "SELECT status,count(*) AS total FROM runs WHERE workspace_id=$1 GROUP BY status ORDER BY status",
                wid,
            )
            workload = await db.fetch(
                """SELECT a.id,a.name,a.role,count(t.id) AS assigned,
             count(t.id) FILTER(WHERE t.status='running') AS running,
             count(t.id) FILTER(WHERE t.status='completed') AS completed
             FROM agents a LEFT JOIN tasks t ON a.workspace_id=t.workspace_id AND a.id=t.agent_id
             WHERE a.workspace_id=$1 GROUP BY a.workspace_id,a.id ORDER BY running DESC,assigned DESC,a.name LIMIT 30""",
                wid,
            )
            recent = await db.fetch(
                """SELECT p.id,p.name,p.created_at,
              (SELECT count(*) FROM runs WHERE workspace_id=p.workspace_id AND project_id=p.id) AS runs
              FROM projects p WHERE workspace_id=$1 ORDER BY p.created_at DESC,p.id LIMIT 20""",
                wid,
            )
        return {
            "totals": dict(totals),
            "runs": [dict(r) for r in runs],
            "workload": [dict(r) for r in workload],
            "projects": [dict(r) for r in recent],
        }

    @router.post("/project")
    async def project(body: Project, user: User, db: Db) -> dict[str, Any]:
        await access(db, body.workspace_id, user["id"])
        row = await db.fetchrow(
            "SELECT id,name,created_at FROM projects WHERE workspace_id=$1 AND id=$2",
            body.workspace_id,
            body.project_id,
        )
        if not row:
            raise HTTPException(404, "Project unavailable")
        runs = await db.fetch(
            """SELECT r.id,r.status,r.plan_revision,r.created_at,count(t.id) tasks FROM runs r LEFT JOIN tasks t
            ON (r.workspace_id,r.project_id,r.id)=(t.workspace_id,t.project_id,t.run_id)
            WHERE r.workspace_id=$1 AND r.project_id=$2 GROUP BY r.workspace_id,r.project_id,r.id ORDER BY r.created_at DESC LIMIT 50""",
            body.workspace_id,
            body.project_id,
        )
        return {"project": dict(row), "runs": [dict(r) for r in runs]}

    @router.post("/search")
    async def search(body: Search, user: User, db: Db) -> list[dict[str, Any]]:
        await access(db, body.workspace_id, user["id"])
        rows = await db.fetch(
            """SELECT id,name FROM projects WHERE workspace_id=$1 AND strpos(lower(name),lower($2))>0 ORDER BY created_at DESC,id LIMIT 20""",
            body.workspace_id,
            body.query.strip(),
        )
        return [dict(r) for r in rows]
