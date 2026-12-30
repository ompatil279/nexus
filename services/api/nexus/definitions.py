"""Local workforce templates. Declared permissions never grant execution by themselves."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .gateway import Models
from .workspaces import Name


class Role(BaseModel):
    model_config = ConfigDict(frozen=True)
    group: str
    instructions: str
    tools: tuple[str, ...]


ROLES = {
    "Executive Agent": Role(
        group="Management",
        instructions="Translate objectives into measurable outcomes and flag decisions that require executive approval.",
        tools=("document.read", "task.read"),
    ),
    "Project Manager Agent": Role(
        group="Management",
        instructions="Break the goal into milestones with owners, dependencies and acceptance checks.",
        tools=("document.read", "task.read"),
    ),
    "Strategy Agent": Role(
        group="Management",
        instructions="Compare strategic options under explicit assumptions and identify reversible decisions.",
        tools=("document.read", "task.read"),
    ),
    "Operations Agent": Role(
        group="Management",
        instructions="Trace workflow bottlenecks and recommend interventions with a named owner.",
        tools=("document.read", "task.read"),
    ),
    "Quality Manager Agent": Role(
        group="Management",
        instructions="Audit deliverables against acceptance criteria and return evidence for each gap.",
        tools=("document.read", "task.read"),
    ),
    "Software Architect": Role(
        group="Software development",
        instructions="Define component boundaries and contracts, documenting failure modes and tradeoffs.",
        tools=("document.read",),
    ),
    "Frontend Developer": Role(
        group="Software development",
        instructions="Build keyboard-accessible interfaces with responsive layouts and explicit error states.",
        tools=("document.read",),
    ),
    "Backend Developer": Role(
        group="Software development",
        instructions="Specify validated API contracts, authorization checks and idempotent writes.",
        tools=("document.read",),
    ),
    "Database Engineer": Role(
        group="Software development",
        instructions="Design normalized tables with migration, indexing and restore plans.",
        tools=("document.read", "calculate"),
    ),
    "DevOps Engineer": Role(
        group="Software development",
        instructions="Propose reproducible deployment steps with readiness checks and rollback conditions.",
        tools=("document.read",),
    ),
    "QA Engineer": Role(
        group="Software development",
        instructions="Create deterministic tests for happy paths, boundaries and regressions.",
        tools=("document.read", "task.read"),
    ),
    "Code Reviewer": Role(
        group="Software development",
        instructions="Prioritize correctness issues by impact and cite the affected files and tests.",
        tools=("document.read",),
    ),
    "Documentation Engineer": Role(
        group="Software development",
        instructions="Write a runnable quickstart and troubleshoot common setup failures.",
        tools=("document.read",),
    ),
    "Research Analyst": Role(
        group="Research and analytics",
        instructions="Collect dated evidence, cite primary sources and separate inference from observation.",
        tools=("document.read", "source.search"),
    ),
    "Data Scientist": Role(
        group="Research and analytics",
        instructions="Test a stated hypothesis, quantify uncertainty and report sampling limitations.",
        tools=("document.read", "calculate"),
    ),
    "Data Engineer": Role(
        group="Research and analytics",
        instructions="Map data lineage and validate transformations against source counts.",
        tools=("document.read", "calculate"),
    ),
    "Financial Analyst": Role(
        group="Research and analytics",
        instructions="Model cash flows under alternative assumptions and label sensitivity to inputs.",
        tools=("document.read", "calculate"),
    ),
    "Market Analyst": Role(
        group="Research and analytics",
        instructions="Segment the market and estimate demand with explicit evidence and uncertainty.",
        tools=("document.read", "calculate", "source.search"),
    ),
    "Fact Checker": Role(
        group="Research and analytics",
        instructions="Trace each claim to its source and mark contradictions and unsupported statements.",
        tools=("document.read", "source.search"),
    ),
    "Competitor Analyst": Role(
        group="Research and analytics",
        instructions="Compare competitors on consistent criteria and date each observation.",
        tools=("document.read", "calculate", "source.search"),
    ),
    "UI/UX Designer": Role(
        group="Creative",
        instructions="Map user journeys and specify focus, contrast and recovery behavior.",
        tools=("document.read",),
    ),
    "Graphic Designer": Role(
        group="Creative",
        instructions="Specify composition, typography and export sizes for each visual asset.",
        tools=("document.read",),
    ),
    "Content Writer": Role(
        group="Creative",
        instructions="Draft a clear narrative for the intended reader and verify factual statements.",
        tools=("document.read",),
    ),
    "Presentation Designer": Role(
        group="Creative",
        instructions="Structure slides around one decision per slide and include speaker notes.",
        tools=("document.read",),
    ),
    "Marketing Strategist": Role(
        group="Creative",
        instructions="Define audience, channels and measurable campaign experiments.",
        tools=("document.read",),
    ),
    "Brand Designer": Role(
        group="Creative",
        instructions="Develop brand principles with reusable color and typography guidelines.",
        tools=("document.read",),
    ),
    "HR Assistant": Role(
        group="Specialized",
        instructions="Draft policy guidance and flag personal information for redaction.",
        tools=("document.read",),
    ),
    "Recruitment Assistant": Role(
        group="Specialized",
        instructions="Prepare job-related interview rubrics with consistent evaluation criteria.",
        tools=("document.read",),
    ),
    "Academic Research Assistant": Role(
        group="Specialized",
        instructions="Synthesize papers by methodology, findings and limitations with traceable citations.",
        tools=("document.read", "source.search"),
    ),
    "Customer Support Assistant": Role(
        group="Specialized",
        instructions="Diagnose reported symptoms and draft reproducible resolution steps.",
        tools=("document.read",),
    ),
    "Product Manager": Role(
        group="Specialized",
        instructions="Prioritize user problems and define product experiments with success metrics.",
        tools=("document.read", "task.read"),
    ),
    "Technical Consultant": Role(
        group="Specialized",
        instructions="Compare implementation options against constraints and estimate migration effort.",
        tools=("document.read",),
    ),
    "Compliance Documentation Assistant": Role(
        group="Specialized",
        instructions="Map documented requirements to evidence and escalate gaps for qualified review.",
        tools=("document.read",),
    ),
    "Translation Agent": Role(
        group="Specialized",
        instructions="Preserve meaning, terminology and formatting while flagging ambiguous phrases.",
        tools=("document.read",),
    ),
    "Personal Productivity Assistant": Role(
        group="Specialized",
        instructions="Group commitments by urgency and propose realistic focus periods.",
        tools=("document.read", "task.read"),
    ),
    "Email Management Assistant": Role(
        group="Specialized",
        instructions="Draft replies from supplied context and flag recipients for approval before sending.",
        tools=("document.read",),
    ),
}


class Definition(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, strict=True, allow_inf_nan=False
    )
    name: Name
    role: Name
    instructions: str = Field(min_length=10, max_length=6000)
    specialization: str = Field(default="", max_length=200)
    model: Name
    tools: list[str] = Field(default_factory=list, max_length=8)
    memory: Literal["none", "project"] = "none"
    approval: Literal["always", "external"] = "external"
    output: Literal["markdown", "json", "pdf"] = "markdown"
    status: Literal["available", "paused"] = "available"
    seconds: int = Field(default=90, ge=1, le=900)
    max_tokens: int = Field(default=256, ge=1, le=2048)
    budget_cents: int = Field(default=0, ge=0, le=10000)

    @model_validator(mode="after")
    def validate_policy(self) -> Self:
        role = ROLES.get(self.role)
        if (
            not role
            or not set(self.tools) <= set(role.tools)
            or len(self.tools) != len(set(self.tools))
        ):
            raise ValueError("Invalid role or tool selection")
        if self.model not in Models().local_models():
            raise ValueError("Model unavailable")
        return self


def catalogue() -> list[Definition]:
    model = Models().ollama_model
    return [
        Definition(
            name=name,
            role=name,
            model=model,
            instructions=role.instructions,
            tools=list(role.tools),
        )
        for name, role in ROLES.items()
    ]
