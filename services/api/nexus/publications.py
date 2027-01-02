"""One approved file on a new PR branch. No base branch writes or automatic retries."""

import re
from collections.abc import Callable
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, StrictBool

from .github_app import GitHub, binding
from .plans import scope
from .studio import File
from .workspaces import Project


class Preview(File):
    base: str = Field(min_length=1, max_length=180)


class Approve(Project):
    preview_id: UUID
    approved: StrictBool


async def current(db: Any, key: tuple[UUID, UUID], path: str) -> Any:
    row = await db.fetchrow(
        "SELECT revision,source FROM code_versions WHERE workspace_id=$1 AND project_id=$2 AND path=$3 ORDER BY revision DESC LIMIT 1",
        *key,
        path,
    )
    if not row or not row["source"].strip():
        raise HTTPException(422, "Choose a nonempty approved file.")
    return row


def routes(
    router: APIRouter, identity: Callable[..., Any], database: Callable[..., Any]
) -> None:
    User = Annotated[dict[str, Any], Depends(identity)]
    Db = Annotated[Any, Depends(database)]

    @router.post("/github-branches")
    async def branches(body: Project, user: User, db: Db) -> dict[str, Any]:
        await scope(db, body, user["id"], True)
        g = GitHub(binding(body.project_id))
        await g.connect()
        return {"repository": g.repo.repository, "branches": await g.branches()}

    @router.post("/github-preview")
    async def preview(body: Preview, user: User, db: Db) -> dict[str, Any]:
        key = await scope(db, body, user["id"], True)
        file = await current(db, key, body.path)
        repo = binding(body.project_id)
        g = GitHub(repo)
        await g.connect()
        if body.base not in await g.branches():
            raise HTTPException(422, "Select a listed branch.")
        head = await g.head(body.base)
        old, mode = await g.read(body.path, head)
        if old == file["source"]:
            raise HTTPException(409, "No changes to publish.")
        if re.search(
            r"(?i)(-----BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[a-z0-9]{20,}|(?:password|secret|api[_-]?key|token)\s*[:=]\s*['\"][^'\"]{6,})",
            file["source"],
        ):
            raise HTTPException(422, "Remove possible credentials before sharing.")
        pid = await db.fetchval(
            """INSERT INTO publications(workspace_id,project_id,actor,path,revision,repository,repository_id,installation,base,head,mode)
            VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11) RETURNING id""",
            *key,
            user["id"],
            body.path,
            file["revision"],
            repo.repository,
            repo.repository_id,
            repo.installation,
            body.base,
            head,
            mode,
        )
        return {
            "id": pid,
            "repository": repo.repository,
            "head": head,
            "base": body.base,
            "revision": file["revision"],
            "path": body.path,
            "original": old,
            "source": file["source"],
        }

    @router.post("/github-publish")
    async def publish(body: Approve, user: User, db: Db) -> dict[str, Any]:
        if not body.approved:
            raise HTTPException(422, "Approval required.")
        async with db.transaction():
            key = await scope(db, body, user["id"], True)
            repo = binding(body.project_id)
            p = await db.fetchrow(
                """SELECT * FROM publications WHERE workspace_id=$1 AND project_id=$2 AND id=$3 AND actor=$4
                AND state='preview' AND created_at>now()-interval '5 minutes' FOR UPDATE""",
                *key,
                body.preview_id,
                user["id"],
            )
            if not p or (p["repository"], p["repository_id"], p["installation"]) != (
                repo.repository,
                repo.repository_id,
                repo.installation,
            ):
                raise HTTPException(409, "Review a fresh preview.")
            file = await current(db, key, p["path"])
            if p["revision"] != file["revision"] or await db.fetchval(
                """SELECT 1 FROM publications WHERE project_id=$1 AND path=$2 AND revision=$3 AND repository_id=$4 AND base=$5 AND head=$6 AND state IN ('publishing','inspect','opened')""",
                body.project_id,
                p["path"],
                p["revision"],
                repo.repository_id,
                p["base"],
                p["head"],
            ):
                raise HTTPException(409, "Revision changed or already submitted.")
            await db.execute(
                "UPDATE publications SET approved_at=now(),state='publishing' WHERE id=$1",
                p["id"],
            )
        g = GitHub(repo)
        branch = "nexus/" + p["id"].hex
        title = "Update " + p["path"]
        state = "blocked"
        try:
            await g.connect(True)
            if await g.head(p["base"]) != p["head"]:
                raise HTTPException(409, "Base moved. Refresh the preview.")
            parent = await g.call("GET", g.root + "/git/commits/" + p["head"])
            state = "inspect"
            tree = await g.call(
                "POST",
                g.root + "/git/trees",
                {
                    "base_tree": parent["tree"]["sha"],
                    "tree": [
                        {
                            "path": p["path"],
                            "mode": p["mode"],
                            "type": "blob",
                            "content": file["source"],
                        }
                    ],
                },
            )
            commit = await g.call(
                "POST",
                g.root + "/git/commits",
                {"message": title, "parents": [p["head"]], "tree": tree["sha"]},
            )
            await db.execute(
                "UPDATE publications SET commit_sha=$2 WHERE id=$1",
                p["id"],
                commit["sha"],
            )
            if await g.head(p["base"]) != p["head"]:
                raise HTTPException(409, "Base moved before branch creation.")
            await g.call(
                "POST",
                g.root + "/git/refs",
                {"ref": "refs/heads/" + branch, "sha": commit["sha"]},
            )
            pr = await g.call(
                "POST",
                g.root + "/pulls",
                {
                    "title": title,
                    "head": branch,
                    "base": p["base"],
                    "body": f"Reviewed NEXUS revision {p['revision']} from {p['head']}.",
                },
            )
            await db.execute(
                "UPDATE publications SET state='opened',pr_number=$2,remote_id=$3 WHERE id=$1",
                p["id"],
                pr["number"],
                pr["id"],
            )
            return {"number": pr["number"], "commit": commit["sha"], "branch": branch}
        except Exception:
            await db.execute(
                "UPDATE publications SET state=$2 WHERE id=$1", p["id"], state
            )
            raise
