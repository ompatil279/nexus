"""Local PostgreSQL integration using the ephemeral test database."""

import asyncio
import os

from nexus.adapters import snapshot

count, attempts = asyncio.run(snapshot("postgres", {"dsn": os.environ["DATABASE_URL"]}))
assert count > 0 and attempts == 1
print("PostgreSQL connector metadata passed")
