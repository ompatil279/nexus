# NEXUS AI progress log

Read the latest entry at the end first. See [verified commits and screenshots](docs/EVIDENCE.md).

## Phase 1 · Step 01

[Tracking issue](https://github.com/ompatil279/nexus/issues/1)

The first slice implements services/api/nexus and services/api/tests. Python 3.12, uv sync --locked, ruff check --fix and python -m pytest -q ran locally. Four readiness cases passed including timeout and redaction. No schema or data migration. See benchmarks/TARGETS.md for future targets.

Continue Step 01 on feat/01-foundation. Verify typing, web client, local dependencies, production build, browser evidence and clean-clone recovery before Step 02. Use the supplied development guide and check the actual branch and PR first.

Local verification update: mypy nexus passed for 3 source files. A TCP-only PostgreSQL 16.2 process and Redis 6.2 running on disposable test ports returned HTTP 200 ready, 503 degraded with PostgreSQL still online after Redis shutdown, and 200 ready after restart. Docker is unavailable locally. The Compose versions require a separate CI check.

Web client in apps/web and tests/status.py published in dd2134f. npm test passed 3 cases, npm run check and npm run build passed. Chromium desktop 1440×900 and mobile 390×844 verified refresh with Tab and Enter, horizontal overflow, live ready → degraded → ready → offline. Screenshots under docs/screenshots. WSL2 instructions in README.md. Backend tests emit a Starlette TestClient deprecation warning. No migrations.

The connected GitHub app creates the remote commits because interactive Git credentials are unavailable. Git fetch and ls-remote verify the resulting SHA and tree. No milestone creation operation in the connector. Use issue #1 and Phase 1 in ROADMAP.md. Verify clean checkout and CI before advancing.

Clean GitHub clone at dd2134f passed uv sync --locked, Ruff, mypy, 4 pytest cases, npm ci --offline, 3 Node tests, TypeScript, Biome, production build and the four live browser runs with disposable PostgreSQL and Redis. The fresh checkout used local package caches and TCP services because this host lacks Docker. Workflow a9c2296 includes Compose, but a hosted result is still unverified. No claim of container parity.

## Step 01 verified
[PR #2](https://github.com/ompatil279/nexus/pull/2) at 6358cf0 passed [Verify Nexus](https://github.com/ompatil279/nexus/actions/runs/52587686312), including Compose service recovery. Six Chromium captures under docs/screenshots/01-*. No remaining technical acceptance gap. Phase 1 is tracked through issues because the connector lacks milestone creation.

## Step 02
Issue #3, feat/02-design-system stacked on feat/01-foundation. Scope the monitor styling, establish theme tokens and shadcn-style local controls, then test the gallery.

Step 02 local checks passed. apps/web/app/theme.css and components/ui use Tailwind with local shadcn conventions and Radix Dialog. Gallery at /gallery has sample data only. npm test (7), npm run check and npm run build passed. Run services/api/.venv/bin/python tests/gallery.py with the production web server. Chromium passed desktop 1440, mobile 390 and narrow 320. Axe found no violations under the selected WCAG tags across default, loading, dialog and compact states. Verified keyboard order, Escape focus restoration, reduced motion and overflow. See docs/screenshots/02-*. No migrations. Next step 03 after verification.

Step 02 confirmed by [hosted CI](https://github.com/ompatil279/nexus/actions/runs/52588604209) for [PR #4](https://github.com/ompatil279/nexus/pull/4). Step 03 stacks on that branch.

Step 03 · issue #5. apps/web/app/page.tsx now serves a server-rendered handoff animation. The original UI moved to /status with its proxy unchanged. app/preview.tsx uses native form controls and details for three explicitly prewritten examples. No AI, external writes, cookies or migrations. Run tests/landing.py with the production server and Chromium.
Seven web tests, lint, types, build and the monitor smoke test passed. Landing pages passed Chromium at 1440, 390 and 320 px with reduced motion, both with scripts blocked and enabled. All nine handoffs, scenario choices and native links worked. Screenshots in docs/screenshots/03-*. Next step 04.

Step 04 A · issue #7. Applied 001_identity.sql twice to a disposable PostgreSQL instance. tests/identity.py passed signup, invalid input redaction, duplicate, origin checks, wrong password, session reuse, logout replay rejection, preference persistence, expiry and throttling with real Redis. Ruff and mypy passed. See ARCHITECTURE.md for cookie deployment and migration decisions. Web onboarding remains.

[Step 03 hosted run](https://github.com/ompatil279/nexus/actions/runs/52589313762) passed. See [PR #6](https://github.com/ompatil279/nexus/pull/6).

Step 04 B · apps/web/app/account and api/auth/[action] forward only permitted actions. WEB_ORIGIN must match the browser, including the port. The current HTTP exception is limited to local development. Email ownership checks and account recovery remain open. No public deployment.
Desktop and mobile Playwright verified account signup, setting and editing a profile, refresh, HttpOnly cookie visibility, sign-out, duplicate signup, incorrect password and successful login. npm test (7), build, TypeScript, Biome, Ruff and landing regression passed. See docs/screenshots/04-*. Next step 05.

[Step 04 CI](https://github.com/ompatil279/nexus/actions/runs/52590269468) passed on [PR #8](https://github.com/ompatil279/nexus/pull/8). Step 05, issue #9, adds migration 002, services/api/nexus/workspaces.py and /workspaces. Run tests/tenants.py and tests/workspaces.py on a disposable stack. Verified last owner protection, expiry, replay, foreign IDs, admin scope and revocation. Chromium passed two-session join and switch tests on desktop and mobile, including removal of the previous invitation code. Seven web tests, production build, TypeScript, Biome, four API tests, Ruff and mypy passed. See docs/screenshots/05-*. Next step 06.

Step 06 · issue #11. Migration 003 adds six tables. See ARCHITECTURE.md and tests/restore.sh. A clean install and a populated upgrade from 002 succeeded with PostgreSQL 16. Replayed migrations and rejected duplicate events, incomplete terminal states, foreign runs and foreign agent assignments. pg_dump and pg_restore matched counts across 12 domain tables and schema_history (one user, two workspaces, two tasks, one run). Synthetic fixture only, no live artifacts. Ruff, mypy and four API tests passed. No UI changes. Next Step 07 after verification.

[Step 05 CI](https://github.com/ompatil279/nexus/actions/runs/52697725370) and [Step 06 CI](https://github.com/ompatil279/nexus/actions/runs/52698073161) passed. Step 07 · issue #13. TanStack Query fetches a repeatable-read summary and ECharts renders run status. Usage reflects recorded events and artifacts. Model charges and tokens have no data source yet. The workload shows up to 30 agents, recent projects up to 20, run details up to 50. tests/dashboard.py compared real SQL task counts with synthetic records, rejected foreign data and checked empty totals. tests/overview.py verified drill-down and switching at 1440 and 390 px. Seven web tests, lint, types and production build passed. No migration. Screenshots under docs/screenshots/07-*. Next Step 08.

[Step 07 CI](https://github.com/ompatil279/nexus/actions/runs/52698629924) passed. Step 08 · issue #15. apps/web/app/dashboard has a shared role-aware navigation shell, Ctrl/Cmd+K project search, and nested project pages. tests/navigation.py verified keyboard selection, drawer focus, collapse, empty search, reload and a second account denied the same URL at 1440 and 390 px. No migration. See docs/screenshots/08-*.

## Phase 1 checkpoint

Production build, seven web tests, lint and type checks passed. On a single disposable PostgreSQL and Redis stack, identity, tenants, dashboard, overview, navigation, gallery, landing, account and workspaces scripts passed sequentially. Use the same commands as .github/workflows/verify.yml. The dashboard examples are fixtures. No release or deployment authorized. PRs are stacked, oldest first. Continue with Step 09 after verification. Verify the latest GitHub run and branch before resuming.

[Step 08 CI](https://github.com/ompatil279/nexus/actions/runs/52699195507) passed. Step 09, issue #17. services/api/nexus/contracts.py and gateway.py normalize text, usage and completion or sanitized error events. CPU Ollama smollm2:135m streamed 38 input and 24 output tokens in the smoke test. A second call was interrupted after the first delta. Configured capability flags are not probes. Cancel flags are checked between received lines. Closing the consumer closes the transport. Hosted SSE and missing credentials tested by fixture only, no paid or remote inference. Ruff, mypy and 20 API unit tests passed. No UI changes. Next Step 10.

[Step 09 CI](https://github.com/ompatil279/nexus/actions/runs/52699720729) passed. Step 10, issue #19. Migrations 004 and 005 add private per-project conversations, turns and selected model. See services/api/nexus/chat.py, apps/web/app/dashboard/chat.tsx and the streaming Next proxy. Create a project from the dashboard. History shows 50 turns and sends up to eight previous completed exchanges to a local model. Only one configured model was installed for live testing. No hosted inference. Repeat the workflow in .github/workflows/verify.yml with tests/chat_api.py and tests/chat_browser.py. For live tests replace the model fixture with Ollama and export LIVE_CHAT=1. Validation passed for rejection of unlisted models, foreign access, duplicate send, stop, refresh during generation, retry with one stored question, fenced code and image suppression (markup fixture). Ruff, mypy, 20 API tests, seven web tests, Biome, TypeScript and production build passed. See docs/screenshots/10-chat-*.jpg. Next check the PR run and continue with Step 11.

[Step 10 CI](https://github.com/ompatil279/nexus/actions/runs/52753719976) passed. See [commits and screenshots through Step 10](docs/EVIDENCE.md).

Step 11, issue #21. services/api/nexus/definitions.py contains 36 validated role templates across five groups. services/api/nexus/agents.py publishes administrator revisions with optimistic concurrency. Migration 006 pins published settings to runs. Ruff, mypy and 35 unit tests passed. With a disposable stack, run PYTHONPATH=services/api uv run --project services/api --env-file .env python tests/agent_versions.py. It rejected an unknown tool, foreign user, duplicate name and stale edit. A run kept the 90-second limit while a new run received 30 seconds. Direct configuration updates and binding deletion failed as expected. These are permission declarations and budgets. Worker enforcement, metrics and tool execution come later. No UI changed. Check the PR workflow before resuming at Step 12.

Step 11 [CI passed](https://github.com/ompatil279/nexus/actions/runs/52808068110) after fixing the integration test import grouping. Run Ruff from services/api.

Step 12, issue #23. Open Agent Studio from workspace navigation. Migration 007 adds private drafts. apps/web/app/dashboard/[id]/studio and services/api/nexus/preview.py implement cloning, local chat, publication and restoration by appending a revision. Ran tests/studio.py against both the CI fixture and local CPU SmolLM2 at 1440 and 390 px. A researcher clone blocked an invalid time limit, resumed a draft after reload, responded in preview, published with 90 seconds, changed to 35 and restored to 90 as version 3. See docs/screenshots/12-*.jpg. Ruff, mypy, 36 unit tests, seven web tests, lint, types and production build passed. Preview limits and draft replacement behavior are in ARCHITECTURE.md. No remote tools or hosted model were used. Next check PR CI then Step 13.

[Step 12 CI](https://github.com/ompatil279/nexus/actions/runs/52808798103) passed. Step 13, issue #25. Migration 008 stores versioned project plans. See services/api/nexus/planning.py, plans.py and apps/web/app/dashboard/planner.tsx. A first SmolLM2 attempt truncated the full plan JSON. A constrained suggestion schema then produced two valid tasks for a transit report. Model quality varies. The recruitment scenario used offline rules, producing seven tasks. Ruff, mypy, 40 API unit tests, seven web tests, lint, TypeScript and production build passed. Run tests/plans_browser.py with the workflow stack. At 1440 and 390 px a cycle failed, v1 survived reload and an edit required fresh acceptance. Foreign read returned 403 and stale approval 409. Unit tests rejected missing and repeated dependencies, fan-out above four and overspending. See docs/screenshots/13-plan-*.jpg. No execution yet. Check CI and resume at Step 14.
