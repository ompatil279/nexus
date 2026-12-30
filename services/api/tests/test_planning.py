import asyncio
import json

import httpx

from nexus.gateway import Gateway, Models
from nexus.planning import outline, propose

goal = "Build a recruitment startup proposal with market research, competitors, financial projections, branding, a landing page and investor presentation."


def test_recruitment():
    plan = outline(goal)
    assert [t.needs for t in plan.tasks] == [
        [],
        ["T01"],
        ["T01"],
        ["T01"],
        ["T04"],
        ["T02", "T03", "T04", "T05"],
        ["T06"],
    ]
    assert plan.tasks[-1].owner == "Presentation Designer"
    assert outline("Prepare a training manual").tasks[-1].output == "Final report"


def test_structured_response():
    def handler(req):
        assert req.url.host == "127.0.0.1"
        assert "Suggestion" in json.loads(req.content)["format"]["$defs"]
        plan = outline("Prepare an annual report")

        return httpx.Response(
            200,
            json={
                "done": True,
                "message": {
                    "content": json.dumps(
                        {
                            "tasks": [
                                t.model_dump(exclude={"needs", "key", "cap"})
                                for t in plan.tasks
                            ]
                        }
                    )
                },
            },
        )

    plan = asyncio.run(propose(goal, Gateway(Models(), httpx.MockTransport(handler))))
    assert plan.goal == goal and plan.budget == sum(t.cap for t in plan.tasks) == 0


def test_recruitment_graph():
    import pytest

    from nexus.plans import validate_graph

    p = outline(goal)
    validate_graph(p)
    for needs, reason in [
        (["T07"], "cycle"),
        (["T99"], "missing"),
        (["T02", "T02"], "duplicate"),
    ]:
        p.tasks[0].needs = needs
        with pytest.raises(ValueError, match=reason):
            validate_graph(p)
    p.tasks[0].needs = []
    p.tasks[4].needs.append("T01")
    p.tasks[-1].needs.append("T01")
    with pytest.raises(ValueError, match="four"):
        validate_graph(p)
    p = outline(goal)
    p.tasks[0].cap = 1
    with pytest.raises(ValueError, match="budget"):
        validate_graph(p)


def test_run_gate():
    from uuid import uuid4

    import pytest
    from fastapi import HTTPException

    from nexus.plans import executable

    class Store:
        accepted = False

        async def fetchrow(self, *args):
            return {
                "revision": 2,
                "accepted_at": self.accepted,
                "plan": outline(goal).model_dump_json(),
            }

    db = Store()
    args = (db, uuid4(), uuid4())
    with pytest.raises(HTTPException):
        asyncio.run(executable(*args, 2))
    db.accepted = True
    with pytest.raises(HTTPException):
        asyncio.run(executable(*args, 1))
    assert asyncio.run(executable(*args, 2)) == outline(goal)
