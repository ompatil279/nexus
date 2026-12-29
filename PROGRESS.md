# Phase 1 · Step 01 in progress

[Tracking issue](https://github.com/ompatil279/nexus/issues/1)

The first slice implements services/api/nexus and services/api/tests. Python 3.12, uv sync --locked, ruff check --fix and python -m pytest -q ran locally. Four readiness cases passed including timeout and redaction. No schema or data migration. See benchmarks/TARGETS.md for future targets.

Continue Step 01 on feat/01-foundation. Verify typing, web client, local dependencies, production build, browser evidence and clean-clone recovery before Step 02. Use the supplied development guide and check the actual branch and PR first.

Local verification update: mypy nexus passed for 3 source files. A TCP-only PostgreSQL 16.2 process and Redis 6.2 running on disposable test ports returned HTTP 200 ready, 503 degraded with PostgreSQL still online after Redis shutdown, and 200 ready after restart. Docker is unavailable locally. The Compose versions require a separate CI check.
