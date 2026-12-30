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
