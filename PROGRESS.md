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

[Step 13 CI](https://github.com/ompatil279/nexus/actions/runs/52809771310) passed. Step 14, issue #27. Migration 009 and services/api/nexus/{orchestration,runs,worker}.py add accepted-plan execution. Ruff, mypy and 42 unit tests passed. Run tests/recovery.py as in CI on disposable services. Two independent PostgreSQL connections confirmed exclusive claims, worker interruption mid-branch, completed-branch reuse, one join, one final artifact, cancellation, foreign denial and duplicate launch recovery with deterministic task fixtures. With MODEL_RUN=1 a separate real five-task CPU SmolLM2 run returned 1,047 characters in the final artifact. Quality was not scored. Local text only. No execution controls in the UI yet. See README.md for API and worker commands. Check PR CI and continue at Step 15.

Step 15, issue #29. Migration 010, services/api/nexus/handoffs.py and worker.py add typed checkpoint references and ordered delivery. Ruff, mypy and 43 API unit tests passed. Run tests/handoffs.py and tests/recovery.py with the disposable workflow stack. Verified arrival 2 then 1, transaction rollback before acknowledgment, replay after delivery, mismatched scope, invalid recipient and artifact, plus five unique handoffs after worker interruption. Internal PostgreSQL delivery only. No UI changes. Check the GitHub runs and proceed to Step 16.

## Phase 2 checkpoint

[Step 15 CI](https://github.com/ompatil279/nexus/actions/runs/52811215571) passed. Step 16, issue #31. services/api/nexus/mission.py and apps/web/app/dashboard/mission.tsx implement authenticated snapshots, cursor replay and run controls. No migration. Direct Git push lacked credentials. Used the connected GitHub account and compared the resulting tree and remote branch.

Ran the verify.yml API and web checks locally. Ruff, mypy, 43 API tests, seven web tests, Biome, TypeScript and production build passed. On fresh PostgreSQL and Redis with the deterministic model fixture, ran tests/chat_api.py, agent_versions.py, recovery.py, handoffs.py, chat_browser.py, studio.py, plans_browser.py and mission_browser.py together. Rejected foreign account and wrong origin. Interrupted a parallel worker, resumed, and compared every streamed sequence and event kind to SQL. At 1440 and 390 px, cancelled a run, launched another, filtered the graph, viewed the report and recovered all 17 entries on reload. See docs/screenshots/16-live-*.jpg. Actual usage billing, pause and reassignment remain open. No hosted inference or release. Check the stacked PR on feat/16-mission-control and its CI before resuming Step 17.

[Step 16 CI](https://github.com/ompatil279/nexus/actions/runs/52912065876) passed. See [PR #32](https://github.com/ompatil279/nexus/pull/32) and [UI commit](https://github.com/ompatil279/nexus/commit/4c9299c04492f8e650f2bed2028d74005205354a).

Step 17 in progress, #33. Migration 011, services/api/nexus/{vault,ingest,extract}.py and tests/vault_api.py add private uploads, background extraction, failed imports and deletion. Ruff, mypy and 58 unit tests passed. With PostgreSQL and a loopback S3rver fixture the MinIO SDK stored two revisions, rejected oversized input and a foreign account, deduplicated a generated PDF, extracted page text, marked corrupt content failed and verified database and object deletion. Office tests use small XML fixtures. The MinIO server could not enumerate network interfaces here. Check real MinIO in CI. Next verify the batch UI, remaining §11 sources and retry behavior. Do not advance to Step 18 until coverage is verified.

[PR #34](https://github.com/ompatil279/nexus/pull/34) adds the document batch interface under apps/web/app/dashboard/vault.tsx. TypeScript, Biome, production build and tests/vault_browser.py passed with the S3 fixture. At 1440 and 390 px, tested an empty vault, two successful imports, a duplicate, a corrupt file, cancelling deletion, confirmed removal and reload. See docs/screenshots/17-vault-*.jpg. Local setup and limitations are in README.md and ARCHITECTURE.md.

Step 17 storage CI correction. GitHub run 52912786810 could not pull the MinIO image. Switched to a checksum-pinned conda-forge server build. Verify the next GitHub run before marking the service tested.

Local OCR now passed on a synthetic image-only PDF in the isolated parser subprocess. Ruff, mypy and 59 API tests passed. See services/api/tests/fixtures/scan.pdf. Verify the hosted build with the new system packages and MinIO first.

Step 17 follow-up. Migration 012 adds source origin. services/api/nexus/catalog.py and apps/web/app/dashboard/vault.tsx support project-specific source labels. A disposable PostgreSQL view was imported through the authenticated API. HTML and pinned GitHub text retrieval used HTTP fixtures, including a rejected redirect. No external customer data was read. Ruff, mypy, 62 API tests, Next production build, TypeScript, Biome, vault_api.py and both vault_browser.py widths passed locally. GitHub runner initially reset the MinIO startup probe, so it now retries connection resets. Recheck CI for PR #34.

Storage image correction. Hosted job 164013704653 showed the executable could not launch in Alpine. readelf confirmed the package requires the glibc loader. The new Debian stage checks its presence during build.

Migration 013 schedules storage retries per source. Simulated a storage outage for one job, checked that the next job completed, made the first job due again and verified recovery. Ruff, mypy, all 62 unit tests and tests/vault_api.py passed locally.

[Step 17 CI](https://github.com/ompatil279/nexus/actions/runs/52973653280) passed on the [verified branch](https://github.com/ompatil279/nexus/commit/8c4dae777135db66f44143f206ede667420e2499) with real MinIO. Also ran all 20 integration scripts through workspace switching on one disposable local stack. Step 18, issue #35, uses the ONNX export of sentence-transformers/all-MiniLM-L6-v2 with attention-mask mean pooling, normalization and embedded Qdrant. Local CPU checks verified an unchanged passage was reused after reopening, a foreign workspace collection was empty, and deletion purged points.

Step 18 B. Run pytest -qs tests/test_retrieval.py from services/api after installing the encoder. The initial threshold missed a travel paraphrase. Tuned on five positive and three negative questions. On a separate synthetic set the top result matched all four labelled pages and both unrelated questions abstained. This tiny check does not establish general accuracy. The 66 API and seven web tests, Ruff, mypy, TypeScript, Biome and production build passed. tests/vault_api.py and vault_browser.py verified a PDF page link, deletion, foreign denial, expanded citation and missing evidence on desktop and mobile. See docs/screenshots/18-*.jpg. Local Qdrant and real CPU embeddings, with S3 fixture. No schema changes. Next verify generation and hosted CI before Step 19.

Step 18 local generation follow-up. An initial unconstrained quote request returned an unsupported selection on one mobile run. Constrained the model to whole sentences and retained independent source checks. A subsequent desktop and mobile run with LIVE_QUOTE=1 and local CPU Ollama selected the verified sentence. The fixture returned an invalid response and both widths showed the fallback. Ruff, mypy, 70 API tests, seven web tests, Biome, TypeScript and production build passed. See docs/screenshots/18-quote-*.jpg. Verify PR #36 CI before Step 19.

[Step 18 CI](https://github.com/ompatil279/nexus/actions/runs/53033113179) passed on 8831607. Step 19, issue #37. Migration 014 stores scoped notes. tests/memory_api.py and chat_api.py passed on disposable PostgreSQL and Redis. A fixture verified that the local chat request contained only a selected preference after relogin. Expiry, stale changes, opt-out, session logout, forget and cross-workspace denial passed across two workspaces. No notes are copied to vector indexes.

Step 19 B. Project chat supports saving, inspecting, selecting, correcting and forgetting notes via dashboard/memory.tsx and the auth proxy. Selection resets after a send attempt. tests/memory_browser.py covers consent, selection, correction, cancelled and confirmed forgetting and overflow at 1440 and 390 px. See docs/screenshots/19-memory-{desktop,mobile}.jpg. Local cumulative integration run passed with disposable PostgreSQL, Redis, S3-compatible storage fixture and model fixture. API pytest (70), web npm test (7), mypy, Ruff, npm run check passed. Previous replies may retain personal details. Workspace policy is scoped to a single workspace. Verify hosted CI on feat/19-memory before Step 20.
Production web build and post-fix reruns of memory_api, memory_browser and chat_browser passed.

[Step 19 CI](https://github.com/ompatil279/nexus/actions/runs/53100232878) passed on a299c13, PR #38.

Step 20, issue #39. Added research.py, notebooks.py, migration 015 and dashboard/research.tsx. 84 API tests and seven web tests passed with Ruff, mypy, TypeScript, Biome and production build. tests/research_browser.py verified review invalidation, refusal without consent, two excerpts, duplicate, outage, reload and cross-workspace denial on both widths. docs/screenshots/20-notebook-*.jpg show synthetic sample data. An embedded instruction was treated as text. Local direct DNS failed and the configured proxy returned 403 for Wikipedia. Check tests/research_live.py on the research PR and the cumulative CI suite before Step 21.

[Step 20 CI](https://github.com/ompatil279/nexus/actions/runs/53101160066) passed on 4ded527, including live PostgreSQL and MySQL article collection on GitHub and the full browser suite.

Step 21, issue #41. Migration 016, nexus/claims.py and dashboard/claims.tsx store exact passages and distinguish conflicting, contradicted, uncertain and textually supported claims. tests/research_browser.py passed both widths, including a $12 vs $15 sample dispute, unsupported number, uncited claim, reload, citation navigation and cross-project denial. See docs/screenshots/21-claims-*.jpg. Ruff, mypy, pytest (95), npm test (7), npm run check and production build passed. Exact comparisons only. Verify hosted CI before Step 22.

[Step 21 CI](https://github.com/ompatil279/nexus/actions/runs/53101987133) passed on 8346739. PR #42.

Step 22, issue #43. Added the React Flow editor (board.tsx), typed workflow API (workflows.py) and migration 017. tests/workflow_api.py verified isolation, invalid graphs and a concurrent save race. tests/workflow_browser.py exercised JSON export and reimport, invalid port and invalid JSON schema rejection, undo, history, reload, adding and connecting nodes, editing instructions and zoom. Fixed mobile overflow and reran at 1440 and 390 px. Evidence in docs/screenshots/22-builder-*.jpg. Local Ruff, mypy, pytest (95), npm run check, npm test (7) and production build passed. Graphs are drafts until Step 23. Verify hosted CI before adding Temporal.

[Step 22 CI](https://github.com/ompatil279/nexus/actions/runs/53103102318) passed on 9aca6d4, PR #44.

Step 23, issue #45. Migration 018, compiler.py, execution_worker.py, durable.py and executions.tsx. Local tests/durable.py killed the worker while waiting, changed the draft, rejected the original revision while offline and verified no file after restart. An approved run wrote one file. tests/execution_browser.py passed desktop rejection and mobile approval with content download. Real Temporal 1.33.0, PostgreSQL and Redis, fixture for Ollama. Evidence in docs/screenshots/23-review-*.jpg. Ruff, mypy, 101 pytest tests, npm run check, seven web tests and production build passed. Seven executable node types are listed in ARCHITECTURE.md. Hosted CI is the next check before Step 24.

[Step 23 CI](https://github.com/ompatil279/nexus/actions/runs/53134055985) passed on 11bce7d. PR #46.

## Phase 3 checkpoint

Step 24, issue #47. Migration 019, schedules.py, scheduler.py and schedules.tsx. The 108 API tests include Asia/Kolkata midnight and both New York DST boundaries. tests/scheduler_api.py passed a real two-connection race, overlap, missed runs and owner downgrade. tests/schedules_browser.py verified desktop and mobile preview, invalid zone handling, schedule creation, pause and resume. See docs/screenshots/24-schedule-*.jpg. Seven web tests, npm run check, production build, Ruff and mypy passed. Check hosted CI and the cumulative demo before Step 25. No release has been approved.

Measured at Step 24 against section 25 of the guide, there are nine page.tsx files, 58 HTTP operations in FastAPI OpenAPI, 30 CREATE TABLE statements in migrations and 36 role templates in ROLES. Templates are not deployed agents. The unit suites contain 115 passing tests, with integration scripts tracked separately. Coverage and concurrency need dedicated measurement.

The Phase 3 local cumulative demo passed with disposable PostgreSQL, Redis, Temporal, an S3-compatible test server and the model fixture. Initial hosted run 53135155495 encountered a connection reset in workflow_browser.py after browser work. Disabled idle HTTP connection reuse in that test client. Both widths passed again locally. All graph assertions remain in place.

[Step 24 CI](https://github.com/ompatil279/nexus/actions/runs/53135518673) passed on 07c18e3, PR #48. Phase 3 cumulative checks passed. No release or merge.

## Phase 4 · Step 25

Migrations 020–021, documents.py, exports.py and studio-docs.tsx. tests/documents_browser.py passed on desktop and mobile including a PDF download, heading, table, citation, restore and stale save. tests/document_exports.py reopened 120 rows plus headers in DOCX, PDF and Markdown. Five PDF pages verified with an explicit break and repeating headers. Another account and expired tickets were denied. See docs/screenshots/25-editor-*.jpg. 108 API and seven web tests, Ruff, mypy, TypeScript, Biome and production build passed. Revision history is snapshot based. Standard PDF fonts limit script coverage. Verify hosted CI before Step 26.

[Step 25 CI](https://github.com/ompatil279/nexus/actions/runs/53168613401) passed on f1efaf1, PR #50.

Step 26, issue #51. finance.py, scenarios.py, migration 022, finance.tsx. Run PYTHONPATH=services/api services/api/.venv/bin/python tests/recalculate.py with LibreOffice installed. Four real recalculations matched hand calculations. Opening INR 120,000 with monthly burn 10,000 gives 12 months and zero closing cash. Higher hiring cost gave six months and −120,000 closing cash. Tested zero burn, negative opening and ±20% stress. tests/finance_browser.py verified saved versions, reload, denied export and reopened private XLSX at both widths. See docs/screenshots/26-model-*.jpg. 114 API tests, seven web tests, Ruff, mypy, TypeScript, Biome and production build passed. Verify hosted CI before Step 27.

[Step 26 CI](https://github.com/ompatil279/nexus/actions/runs/53169896665) passed on 376b438, PR #52.

Step 27, issue #53. Migration 023, datasets.py, baselines.py, experiments.py and data-lab.tsx. pytest (122), Ruff, mypy, npm test (7), npm run check and production build passed. tests/test_baselines.py checked held-out extremes, training-only medians and scaling, identical metrics on repeat and the MLflow JSON artifact. tests/data_browser.py uploaded CSV on desktop and XLSX on mobile, trained twice per file, checked distinct run IDs, matching metrics and foreign denial. See docs/screenshots/27-data-*.jpg. Synthetic data only, numeric predictors only, no accuracy claim. Next verify hosted CI before Step 28.

[Step 27 CI](https://github.com/ompatil279/nexus/actions/runs/53171302073) passed on d5789c4, PR #54.

Step 28, issue #55. Migration 024, decks.py, presentation.py and decks.tsx. Ruff, mypy, pytest (122), npm run check, npm test (7) and production build passed. tests/deck_api.py checked project boundaries and approval. tests/decks_browser.py downloaded and reopened desktop and mobile exports. PYTHONPATH=services/api python tests/slides.py compared 17 values with Calc, checked notes and rendered all four pages with Impress. Visual inspection found no clipping on the sample. Other fonts or long inputs may reflow. See docs/screenshots/28-deck-*.jpg. Next verify hosted CI before Step 29.

[Step 28 CI](https://github.com/ompatil279/nexus/actions/runs/53172903217) passed on ed449ab, PR #56.

Step 29, issue #57. Migration 025, studio.py, studio.tsx and code-pane.tsx. Ruff, mypy, pytest (122), npm run check, npm test (7) and production build passed. tests/studio_api.py checked stale tokens, changed content, path restrictions and cross-project denial. tests/studio_browser.py covered Monaco tabs, search, pre-autosave reload, approval, history, restore and rejection at both widths. Ollama suggestions used tests/model_fixture.py. No live generation or execution tested. See docs/screenshots/29-studio-*.jpg. Next verify hosted CI before Step 30.

[Step 29 CI](https://github.com/ompatil279/nexus/actions/runs/53174427878) passed on fe4b7ec, PR #58.

Step 30, issue #59. Migration 026, sandbox.py, jobs.py, job_worker.py and runner.tsx. Ruff, mypy, pytest (124), npm run check, npm test (7) and production build passed. tests/job_browser.py verified stale and foreign denial, explicit consent, concurrency cap, worker unavailability and replay rejection on both widths. No Docker locally. CI runs tests/sandbox_live.py and the browser on real Docker. See docs/screenshots/30-sandbox-*.jpg. Next verify hosted CI before Step 31.

[First Step 30 run](https://github.com/ompatil279/nexus/actions/runs/53175658679) was marked cancelled at the job deadline. Individual Docker, API, web and recovery checks passed, including the browser tests on the real Docker worker. Hosted package downloads consumed most of the 20 minutes. Raised the job timeout to 35 minutes without changing test limits. Rerun required.

[Step 30 CI](https://github.com/ompatil279/nexus/actions/runs/53178181304) passed on b8e936e, PR #60.

Step 31, issue #61. Migration 027, github_app.py, publications.py and publish.tsx. Ruff, mypy, pytest (125), npm run check, npm test (7) and production build passed. tests/github_browser.py verified project denial, revoked credentials, executable mode, symlink and submodule rejection, stale heads, approval, replay and duplicate previews using mocked GitHub transport and signing with real PostgreSQL and Chromium. No live GitHub App credentials used. See docs/screenshots/31-github-*.jpg. Next verify hosted CI before Step 32.

[Step 31 CI](https://github.com/ompatil279/nexus/actions/runs/53265446331) passed on 5abab6f, PR #62.

Step 32, issue #63. Migration 028, adapters.py, data_adapters.py, hub.py and hub.tsx. Ruff, mypy, pytest (149), npm run check, npm test (7) and production build passed. tests/test_adapters.py, tests/connector_db.py and tests/hub_browser.py exercised 25 adapters. See docs/CONNECTORS.md for fixture coverage. Phase 4 cumulative local run passed documents_browser, document_exports, finance_browser, data_browser, deck_api, decks_browser, studio_api, studio_browser, job_browser, github_browser, connector_db and hub_browser. Local execution used isolation-unavailable mode. Measured 17 Next pages, 85 OpenAPI operations and 41 CREATE TABLE statements. No release or merge. See docs/screenshots/32-hub-*.jpg. Next verify hosted CI before Step 33.

[Step 32 CI](https://github.com/ompatil279/nexus/actions/runs/53266817247) passed on 2ab9277, PR #64.

Step 33, issue #65. Migration 029, market.py and market/market.tsx. Ruff, mypy, pytest (149), npm run check, npm test (7) and production build passed. tests/package_api.py and tests/market_browser.py verified private releases, extra-field denial, search, rating replacement, approval of v1, rejection of v2, v2 upgrade and restoration of v1 as agent revision 3. Both screen sizes passed. No cross-workspace publication. See docs/screenshots/33-market-*.jpg. Next verify hosted CI before Step 34.
