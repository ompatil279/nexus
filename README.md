# NEXUS AI

Autonomous AI workforce platform · [Roadmap](ROADMAP.md) · [Architecture](ARCHITECTURE.md) · [Progress](PROGRESS.md)

The status screen reports live API, database and cache health. No hosted account or model key is required.

## Local development

Use Node 24, Python 3.12, uv and Docker Compose v2 on Linux or WSL2. From the repository root, create a private local configuration on first use. Preserve an existing .env when restarting.

```sh
test -f .env || (umask 077 && sed "s/replace_me/$(openssl rand -hex 20)/g" .env.example > .env)
docker compose up -d --wait
cd services/api
uv sync --locked
uv run --env-file ../../.env python -m nexus.migrate
uv run uvicorn nexus.main:create_app --factory --env-file ../../.env
```

In a second terminal from the root:

```sh
cd apps/web
npm ci
npm run dev -- --hostname 127.0.0.1
```

Open http://127.0.0.1:3000 for the demo or http://127.0.0.1:3000/status for live service checks. The web server defaults to http://127.0.0.1:8000. Set API_ORIGIN in its shell for a custom upstream. Keep database credentials out of the web environment.

Run `uv run python -m pytest`, `uv run ruff check nexus tests` and `uv run mypy nexus` in services/api. Run `npm test && npm run check && npm run build` in apps/web with the dev server stopped.

## Reproduce the outage test

Use a dedicated stack. Run the production build with npm start and keep the API running. In a third terminal from the root:

```sh
services/api/.venv/bin/playwright install chromium
services/api/.venv/bin/python tests/status.py ready
docker compose stop redis
services/api/.venv/bin/python tests/status.py degraded
docker compose up -d --wait redis
services/api/.venv/bin/python tests/status.py ready
```

Stop the API and run the same test with `offline`. Screenshots are written under docs/screenshots. Stop the web server and run `docker compose down` to retain the database volume.

Visit /gallery for the interactive design system. Run services/api/.venv/bin/python tests/gallery.py against the production server for keyboard and axe checks.

## Accounts

Use Get started at http://127.0.0.1:3000. Use that exact origin for local account requests. Choose a fresh test password of 12–128 characters. Email verification, recovery and MFA are pending. Run tests/identity.py with DATABASE_URL configured and tests/account.py with both apps and Chromium against disposable services only. Both tests create users.

From My profile open Workspaces. Create an organization, then add workspaces. Membership is organization-wide. Deliver the 24-hour single-use invitation code privately to the intended recipient. No email is sent.

## Disposable restore rehearsal

With the local Compose database running, run `USE_COMPOSE=1 uv run --project services/api --env-file .env bash tests/restore.sh` from the root. Use the default local database URL format without query parameters. The test creates and cleans up two randomly named databases. It checks empty installation, upgrade from populated migration 002, replay, tenant constraints, a custom-format dump and restore, and all public table counts. Never use production credentials for the fixture tests.

Open the dashboard from Workspaces. New organizations start empty. The dashboard screenshots show the test fixture loaded by tests/overview.py, which requires a disposable database. The app never seeds sample projects automatically.

In the dashboard use Ctrl+K or Cmd+K to search projects, Tab to select a result, Enter to open and Escape to close. Project URLs check access on reload.

## Local inference

Start Ollama on loopback port 11434, pull smollm2:135m and run `uv run python -m nexus.check_model` from services/api. Override OLLAMA_MODEL in the API environment for a different installed local model. The small default is for transport testing. Hosted inference is optional, requires a server-side HOSTED_KEY and per-request external approval. The hosted adapter has only been tested with fixtures. No fallback sends local prompts externally.

## Project chat

Start the local model as above, then open a workspace dashboard, choose New project and enter a name. The project page supports local chat. Each user has one private conversation per project. The screen shows the last 50 turns. The local model receives up to eight prior completed turns. Stop retains the partial reply, and Retry replaces that reply in the same turn. The optional hosted adapter is not exposed to project chat.

For more choices in project chat, set the API environment variable `OLLAMA_ALTERNATIVES` to a JSON array of locally installed model tags. For example, use `export OLLAMA_ALTERNATIVES='["qwen2.5:0.5b"]'` after pulling that model. Restart the API. Run Ollama with `OLLAMA_NO_CLOUD=1`. The selector shows configured names and does not probe installation or download weights.

## Local worker

Run the API, migrations and loopback Ollama as above. In another terminal from services/api run `uv run --env-file ../../.env python -m nexus.worker`. Keep cloud and LangSmith tracing disabled. Use the same local models in both processes. Each process handles one run at a time, with at most two active local tasks. Stop a worker with Ctrl+C and restart it to resume from the last committed task outputs.

The execution API uses the authenticated API session, origin and X-Nexus-Request header. Save and accept a version in the project page. POST /auth/start-run with workspace_id, project_id, revision and a fresh request_key UUID. Reuse that key only to retry that launch. Optional assignments map task keys to published agent UUIDs with the matching role. POST /auth/run-result or /auth/cancel-run with workspace_id, project_id and run_id. See tests/recovery.py for a runnable example on an isolated database. Never run the test worker against shared queues.

### Mission Control

Start the worker and local model described above. Open a project, generate a plan, save it and accept it as an owner or admin. Click **Run plan** to start execution. Select a task to filter handoffs, switch to **List view** to inspect requirements and cost caps, or use **Cancel run** to stop. A finished run exposes **View report**. Reload to reopen the latest planned run.

For HTTP development, use the same hostname for the web app and API (default 127.0.0.1 on ports 3000 and 8000). Match WEB_ORIGIN exactly. For HTTPS, route WebSocket upgrades under /mission/ to FastAPI on the same host. NEXT_PUBLIC_MISSION_ORIGIN can override the socket origin at build time. Never include credentials in that value.

### Knowledge Vault (Step 17 in progress)

For a fresh, private local development stack only, add the following settings once from the repository root. Keep the generated credentials in the ignored .env file. Use a dedicated non-versioned bucket. The local profile uses the service administrator for setup and testing. Provision separate bucket-scoped application credentials and enable TLS before any shared deployment.

```bash
umask 077
printf '\nVAULT_ACCESS=nexuslocal\nVAULT_SECRET=%s\nVAULT_TLS=false\n' "$(openssl rand -hex 24)" >> .env
docker compose --profile vault up -d --build
curl --retry 20 --retry-connrefused --retry-delay 1 -fsS http://127.0.0.1:9000/minio/health/live
cd services/api
uv sync --locked
uv run --env-file ../../.env python -m nexus.migrate
uv run --env-file ../../.env python -c 'from nexus.vault import Storage; s=Storage(); c=s.client(); c.bucket_exists(s.vault_bucket) or c.make_bucket(s.vault_bucket)'
uv run --env-file ../../.env python -m nexus.ingest
```

Restart the API with the same environment. Keep the ingestion worker running in Linux or WSL2. In a project, use **Choose documents** as an owner or administrator. Duplicate content reuses the existing project source. A changed file with the same name gets a new version. To remove a version, select the trash icon and then **Delete version**. Failed uploads and imports have separate states. A failed import retains the original until deletion.

The local vault profile builds a Linux amd64 image with the checksum-pinned conda-forge MinIO executable. Use a BuildKit-enabled Docker installation.

For English scanned PDF pages, install the local OCR tools in WSL2 or Linux with `sudo apt-get install poppler-utils tesseract-ocr tesseract-ocr-eng`. Image-only pages are labelled OCR. The 15-second document timeout can reject large scans.

### Approved snapshot imports

An operator can set VAULT_FEEDS in the API environment to a JSON array. Each entry must include workspace_id, project_id, label, kind and location. Use a unique stable label of up to 64 letters, digits, underscores or hyphens per project. The API lists labels and types only for administrators of the matching project. Clicking **Import** reads a snapshot. No automatic sync runs.

- website accepts one trusted HTTPS page with no redirects, query string, credentials or fragment. It extracts visible text without executing scripts.
- github accepts one public raw.githubusercontent.com text file pinned to a 40-character commit SHA.
- postgres accepts a secret connection string for a dedicated read-only user with SELECT on public.nexus_export. The view must contain at most 1,000 authorized rows.

Use only reviewed destinations. Restrict outbound traffic at deployment. Locations are operator configuration and must stay outside Git. Extracted text may contain untrusted instructions. Treat it as reference data.

### Find evidence

In services/api, run `uv sync --locked` and `uv run python -m nexus.encoder` once to download and verify the pinned MiniLM tokenizer and ONNX weights (about 87 MiB). Set NEXUS_ENCODER to use a preloaded folder. The API and ingestion worker must share a private local NEXUS_INDEX directory. Both default to the same repository-local .nexus tree. No hosted inference or external document transfer is needed.

Ask a question after a source is ready. Expand a citation to inspect its file, version, location and exact passage. The first request creates vectors. The local configuration handles up to 100 ready versions and 512 passages per project. Reduce the source set if a limit is reached. Retrieval searches the latest ready version of each filename. Results are ranked excerpts, and relevance can be imperfect.

The **Select a short quote with local Ollama** option asks the local model to choose text from the highest-ranked passage. The API checks that the supporting text exists and that the selected answer occurs within it. On invalid output or model unavailability it shows the original passage with a fallback notice. This checks quotation fidelity only. Review the surrounding evidence before using the answer.

### Project memory

Apply migration 014 with the usual migration command. Under project chat, open Memory, choose a scope and expiry and explicitly consent before saving. Select notes individually for each send. Preferences are private across your projects in one workspace. Admins can publish shared workspace policies. Check the audience before saving. Forgetting a note leaves previous conversations intact.

### Research notebook

After migration 015, open a project and choose New comparison. Enter two to six English Wikipedia article titles and focus terms. Review the proposed addresses, then approve collection. Owners and administrators can save comparisons. Members can inspect the last twenty. Checked dates are collection times, not publication dates. The offline sample saves fictional prices and never contacts publishers.

For an explicit live smoke test, run `PYTHONPATH=services/api services/api/.venv/bin/python tests/research_live.py` in WSL. This reads the PostgreSQL and MySQL articles only.

### Workflow builder

Apply migration 017, run npm ci in apps/web, open a project and choose Open workflow builder. Load the branching example or click a node type. Choose the output and destination in the inspector or drag between handles. Wait for Saved before leaving. Restore creates a new version. If another editor saved first, export your local JSON before reloading. Never put credentials in a workflow.

### Durable local runs

Apply migration 018, install Temporal CLI 1.11.0, start Ollama with the configured model, then start Temporal on loopback in WSL. Keep the database file outside the repository.

```sh
temporal server start-dev --ip 127.0.0.1 --headless --db-filename "$HOME/nexus-temporal.db"
```

In another terminal, from services/api, run `uv run --env-file ../../.env python -m nexus.execution_worker`. In the builder, connect Manual → Agent → Review → Save file. Choose the accept port on Review. Save the workflow, run it and inspect the draft before approving. Expand recorded steps to download the resulting private text. The local development server should remain private.

### Recurring starts

With migration 019 applied and the execution worker running, open Schedules in the workflow inspector. Choose a saved runnable graph, a five-field numeric cron expression and an IANA zone. The default is midnight in Asia/Kolkata. Preview three local starts, then create the schedule. It stays on that revision. Pausing leaves running work intact. Resuming skips the paused interval. Recent starts shows the last ten dispatch decisions. The run panel shows execution outcomes.

### Document Studio

Apply migrations 020 and 021 and install dependencies with npm ci and uv sync --locked. Open a project and choose Document Studio. Add sections, a table, a page break or a saved notebook citation. Save a revision before exporting. Only the account that created a download can open its link, for five minutes. Drafts are local until saved.

### Financial model

Apply migration 022 and open Financial model from a project. Save named scenarios, switch between assumptions and choose XLSX for a private export. Edit the blue cells in Inputs and recalculate with LibreOffice Calc or Excel. The 12-month projection excludes financing, taxes and changing headcount. Use a spreadsheet engine for formula results.

### AI Data Scientist

Apply migration 023 and install the API lockfile. Open AI Data Scientist, select a CSV or plain first XLSX sheet and inspect the distributions. Use independent observations, unique column names and numeric predictors. Select a target and task. Remove identifiers, duplicate observations and any features derived from the label before fitting. The fixed 80/20 holdout is inappropriate for temporal or grouped rows. For reproduction use the identical file, target, task, predictor order and dependency versions. MLflow records run metadata under .nexus/mlflow relative to the API working directory.

### Presentation Studio

Apply migration 024 and sync API dependencies. Save a financial scenario and a research notebook in the same project. Choose both in Presentation Studio, review the excerpt and projection, edit the four titles and notes and approve the outline. Use PPTX to download a private editable copy.

### Code Studio

Apply migration 025 and run npm ci in apps/web. In Code Studio add a path like src/main.py. Paste source, wait for the private save, review and approve. History lets you compare and restore a prior revision as a new draft. Search matches names and contents. Suggest patch sends the approved file and instruction to local Ollama. Review all generated content. Avoid credentials. No execution in this step.

### Isolated Python execution

Apply migration 026. Use a dedicated disposable Linux Docker worker host with resource controls and a reviewed, credential-free python:3.12-slim-bookworm image. Set NEXUS_PYTHON_IMAGE to its full local sha256 image ID. In services/api run uv run --env-file ../../.env python -m nexus.job_worker with private database access. Keep Docker access away from the API and browser. Approve one saved .py revision in Code Studio. Jobs use only that file and the Python standard library. Use trusted projects while evaluating this feature. Docker shares a kernel with its host.

### GitHub review

Apply migration 027. Install your GitHub App only on the selected repository with Contents and Pull requests read/write permissions. Configure API-only NEXUS_GITHUB_CLIENT_ID, NEXUS_GITHUB_KEY_FILE pointing at a protected PEM outside the repository and NEXUS_GITHUB_PROJECTS as a JSON map from project UUID to {"installation":12,"repository_id":1234,"repository":"owner/name"} with real IDs. Open GitHub review in Code Studio. Choose one approved file and one of the first 100 branches. Review for secrets and approve within five minutes.

### Integration Hub

Apply migration 028 and see [connector setup and verification matrix](docs/CONNECTORS.md). Per-project approvals enable read-only metadata snapshots and signed webhook counts.

### Agent marketplace

Apply migration 029. Open Agent Studio and select Agent marketplace. Administrators publish curated configurations and install a specific release after reviewing its permissions. Members can search and rate previously installed versions. To roll back, select a prior version and approve Restore. Local Agent Studio changes block replacement to preserve edits.
