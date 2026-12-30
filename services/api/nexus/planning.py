"""Generate editable proposals without scheduling work or authorizing expenditure."""

import re
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from .contracts import Completion, Delta, Done, Message
from .definitions import ROLES
from .gateway import Gateway, Models

Goal = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=8, max_length=2000)
]
Text = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)
]
Key = Annotated[str, StringConstraints(pattern=r"^T[0-9]{2}$")]
Cents = Annotated[int, Field(strict=True, ge=0, le=100000)]


class Suggestion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Text
    owner: Text
    output: Text
    criteria: Text

    @field_validator("owner")
    @classmethod
    def role(cls, v: str) -> str:
        if v not in ROLES:
            raise ValueError("Select a catalogue role")
        return v


class Task(Suggestion):
    key: Key
    needs: list[Key] = Field(max_length=16)
    cap: Cents = 0


class Ideas(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tasks: list[Suggestion] = Field(min_length=2, max_length=5)


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    goal: Goal
    budget: Cents = 0
    tasks: list[Task] = Field(min_length=1, max_length=24)


def outline(goal: str) -> Plan:
    tasks: list[Task] = []

    def add(
        title: str, owner: str, needs: list[str], output: str, criteria: str
    ) -> str:
        key = f"T{len(tasks) + 1:02}"
        tasks.append(
            Task(
                key=key,
                title=title,
                owner=owner,
                needs=needs,
                output=output,
                criteria=criteria,
            )
        )
        return key

    market = bool(re.search(r"market|startup|competitor", goal, re.IGNORECASE))
    root = add(
        "Research the target market" if market else "Define scope and evidence",
        "Market Analyst" if market else "Research Analyst",
        [],
        "Research brief",
        "Identify the audience, assumptions and dated sources.",
    )
    branches = []
    if re.search("competitor|competition|competitive", goal, re.IGNORECASE):
        branches.append(
            add(
                "Compare competitors",
                "Competitor Analyst",
                [root],
                "Comparison matrix",
                "Compare at least three alternatives on the same criteria.",
            )
        )
    if re.search("financ|forecast|pricing|revenue", goal, re.IGNORECASE):
        branches.append(
            add(
                "Model the financial outlook",
                "Financial Analyst",
                [root],
                "Projection table",
                "Separate assumptions from formulas and check totals.",
            )
        )
    brand = root
    if re.search("brand|logo|identity", goal, re.IGNORECASE):
        brand = add(
            "Develop the visual identity",
            "Brand Designer",
            [root],
            "Brand guidelines",
            "Specify accessible colors, type and voice.",
        )
        branches.append(brand)
    if re.search("website|landing page|web app|prototype", goal, re.IGNORECASE):
        branches.append(
            add(
                "Build the web prototype",
                "Frontend Developer",
                [brand],
                "Responsive page",
                "Verify keyboard navigation, links and mobile layout.",
            )
        )
    if not branches:
        for part in re.split(r"[.;\n]+|\s+and then\s+", goal, flags=re.IGNORECASE):
            if part.strip():
                branches.append(
                    add(
                        part.strip()[:220],
                        "Technical Consultant",
                        [root],
                        "Working draft",
                        "Address the stated requirement and list unresolved assumptions.",
                    )
                )
            if len(branches) == 4:
                break
    review = add(
        "Review the deliverables",
        "Quality Manager Agent",
        branches,
        "Review report",
        "Check every requested output and flag unsupported claims.",
    )
    slides = bool(re.search("presentation|deck|slides", goal, re.IGNORECASE))
    add(
        "Prepare the investor presentation"
        if slides
        else "Assemble the final response",
        "Presentation Designer" if slides else "Documentation Engineer",
        [review],
        "Slide outline" if slides else "Final report",
        "Include reviewed findings, limitations and next decisions.",
    )
    return Plan(goal=goal, tasks=tasks)


async def propose(goal: str, gateway: Gateway | None = None) -> Plan:
    schema = Ideas.model_json_schema()
    schema["$defs"]["Suggestion"]["properties"]["owner"]["enum"] = list(ROLES)
    request = Completion(
        output_schema=schema,
        max_tokens=1500,
        messages=[
            Message(
                role="system",
                content="Create 3 sequential tasks for the goal. Keep titles, outputs and acceptance criteria under ten words each. Return only JSON. Roles: "
                + ", ".join(ROLES),
            ),
            Message(role="user", content=goal),
        ],
    )
    text = ""
    async for event in (gateway or Gateway(Models())).stream(request):
        if isinstance(event, Delta):
            text += event.text
        if isinstance(event, Done):
            draft = Ideas.model_validate_json(text)
            return Plan(
                goal=goal,
                tasks=[
                    Task(
                        **task.model_dump(),
                        key=f"T{i:02}",
                        needs=[f"T{i - 1:02}"] if i > 1 else [],
                    )
                    for i, task in enumerate(draft.tasks, 1)
                ],
            )
    raise ValueError("Local planner unavailable")
