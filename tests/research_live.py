"""Small opt-in live integration probe with public titles only."""

import asyncio
from uuid import uuid4

from nexus.research import Comparison, collect

body = Comparison(
    workspace_id=uuid4(),
    project_id=uuid4(),
    subjects=["PostgreSQL", "MySQL"],
    focus="database",
    approved=True,
)
rows = asyncio.run(collect(body))
for row in rows:
    print(row["title"], row["checked"], row["state"])
assert len(rows) == 2 and all(
    r["state"] == "excerpt" and "database" in r["excerpt"].lower() for r in rows
)
