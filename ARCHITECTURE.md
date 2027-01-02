# Nexus AI architecture decisions

## 001 · Start with two deployable boundaries

The browser talks only to Next.js. Its server reads API_ORIGIN and forwards a fixed readiness request with a deadline. Both layers validate the result and discard extra fields. FastAPI owns settings, probes and future business rules. Keep domain routers and adapters in services/api/nexus until they require independent scaling. No database credentials go to the web process.

## 002 · Distinguish liveness from admission

GET /health/live verifies the process. GET /health/ready runs SELECT 1 and PING concurrently with a per-service timeout. A missing database makes the platform unavailable. Loss of Redis degrades the platform and must prevent queue admission. Both failures return 503 with per-service evidence. A failed transport or invalid response produces 502 at /api/health and unknown dependency states. No caching, exception text, saved probe history or fabricated uptime. Probe latency includes connection setup. Keep probes internal until ingress rate limiting exists.

## 003 · State and future boundaries

PostgreSQL owns durable state. Redis is disposable. Step 04 introduces users and migrations. Step 05 introduces server-validated workspace membership. Subsequent project data must carry tenant keys. Require scoped tool permissions and explicit review of external writes. No agent tools are enabled today.

Reserve apps/{landing-page,admin} for independent front ends if required. Extract authentication, orchestration, agent-runtime, workflow-engine, memory-service, knowledge-service, model-gateway, tool-service, evaluation-service and artifact-service under services as load and isolation require. Keep agents/{management,research,development,analytics,creative,quality} distinct from intelligence/{rag,embeddings,model-routing,memory,evaluation}. Use integrations/{github,google,microsoft,productivity} for consent-aware adapters, workflows for templates, packages for shared contracts, database for migrations, infrastructure for deployment, tests for cross-service checks, benchmarks for measurements and docs for evidence. Introduce optional runtimes through Compose profiles.

## 004 · Sessions and migrations

Apply versioned SQL with python -m nexus.migrate from services/api before API startup. The transaction takes an advisory lock and verifies applied checksums. Back up before upgrades. Roll back code while retaining additive tables, or restore the pre-upgrade backup in an isolated database.

Store Argon2id hashes, random opaque session tokens in HttpOnly SameSite=Lax cookies and token digests in PostgreSQL. Sessions expire after eight hours. A custom header and exact Origin are mandatory on mutations. Configure WEB_ORIGIN on the API to match the public web origin. HTTPS uses a Secure __Host- cookie. Only loopback development on port 3000 permits HTTP. Keep FastAPI internal. Redis limits signup and login per account and globally and refuses authentication if unavailable. These development limits need review before public rollout.

## 005 · Organization boundary

Membership applies to every workspace in the organization. Owners manage roles and admins may create workspaces and invite members. All membership changes serialize on the organization row. Removing or changing a role revokes that user's outstanding invites. Invitation tokens are random, stored as digests and consumed by one transactional delete bound to the authenticated email and a 24-hour deadline. The issuer must deliver the code privately. There is no email delivery or verified mailbox ownership yet.

## 006 · Tenant constraints

Every project child carries its parent's full composite key. A workspace-scoped agent can only be assigned inside that workspace. Application authorization must still check membership before reads and writes. Events carry ordered per-run sequence numbers and JSON objects. Artifacts store metadata only until object storage arrives.

```mermaid
erDiagram
  organizations ||--o{ workspaces : contains
  organizations ||--o{ memberships : grants
  users ||--o{ memberships : holds
  users ||--o{ sessions : opens
  organizations ||--o{ invitations : issues
  workspaces ||--o{ projects : contains
  workspaces ||--o{ agents : defines
  projects ||--o{ runs : starts
  runs ||--o{ tasks : schedules
  agents o|--o{ tasks : handles
  runs ||--o{ run_events : records
  tasks ||--o{ artifacts : produces
```

## 010 · Project chat

Migration 004 keys conversations by workspace, project and account. Each turn has a client-generated UUID. A partial unique index serializes live responses per thread. Stream attempts update only their own revision, so a late response cannot overwrite a retry. On delivery failure, a stale in-progress turn is recoverable after three minutes. Conversation text is persisted in PostgreSQL and requires the same access and backup protections as other private data.

Migration 005 records the selected model per attempt on the turn. Existing turns can have a null model. The API checks a local allowlist before taking the conversation lock. Retry replaces the attempted completion on the same row. A page reload reads saved fragments and polls every 1.5 seconds until terminal. Inactive streams older than three minutes become retryable on access.

## Workforce configuration

GET-equivalent authenticated POST /auth/agents returns the built-in templates and the workspace's latest published definitions. Templates are application data, so loading them creates no tenant records. Owners and admins publish with an expected revision. PostgreSQL serializes changes per agent. Each publish stores a full definition. Read /auth/revisions for history and publish a previous definition as a new version to restore it. Call agents.pin inside a run creation transaction for each selected agent. The composite foreign keys bind to the same workspace. Retry reads the original version. Configuration and binding triggers reject direct rewrites, while parent deletion can cascade. These controls do not authorize any tool invocation.

## Agent Studio

Migration 007 stores one validated draft per workspace and editor. A new save replaces that editor's previous draft. Published versions remain available independently. Preview runs use the same administrator guard and local model allowlist as publication. The server constructs the system message from the definition and accepts at most three previous exchanges plus a new user question. It sends no tool definitions, credentials, workspace records or project memory. The preview returns plain text only, with a 128-output-token and 90-second ceiling, further reduced by the agent limits. Editing the configuration unmounts the transcript. No preview data is written to chat history.

## Task planning

A goal can be expanded with deterministic English rules or an explicit local Ollama request. AI suggestions are constrained to 2–5 sequential tasks. The server assigns keys and zero cost caps. Offline rules build parallel branches for recognized deliverables. Users may edit dependencies and add or remove tasks up to 24. Each task can feed four others, with up to 16 prerequisites. Graph validation uses a topological sort and enforces unique keys, valid references, distinct edges and an aggregate budget. All caps are integer US cents.

Each project has a series of immutable plan bodies. Owner and admin updates lock the project row and compare the expected revision before appending. Acceptance attaches to that exact saved revision. Workers must call plans.executable under the project lock at run creation. Acceptance grants no external permissions. Members have read access only.

## Execution

Migration 009 extends runs, tasks and artifacts. A launch transaction checks the accepted plan under a project lock, copies role settings to task rows and pins explicit assignments. Launch retries reuse a project-scoped request UUID. A session-level PostgreSQL advisory lock keeps workers from processing the same run concurrently. A dropped session releases its lock. A replacement worker rebuilds the LangGraph DAG from the saved plan, replaying committed outputs and recomputing unfinished nodes. A task may repeat inference if the worker stops before the checkpoint commits. Local generation has no external tools or paid provider. The worker passes at most 650 characters per predecessor and emits text only. One final artifact per run is enforced by an effect key in the same transaction as completion. Cancellation marks pending work terminal, and workers check for it every 250 ms between database operations. Failed jobs require a fresh launch.

## Ordered team handoffs

Migration 010 scopes each sender and recipient to a task in the same run. Each task represents its pinned agent configuration. A handoff references the sender checkpoint and optionally an artifact owned by that sender. A stable correlation UUID identifies each graph edge. The worker inserts the handoff and outbox record with the checkpoint and drains committed messages on startup and after each task. The run row serializes delivery. A gap holds back later sequence numbers. Publication into run_events and acknowledgment commit together. The outbox contains no prompts or model text. This guarantee covers PostgreSQL delivery only.

## Mission Control

FastAPI accepts same-origin session cookies on /mission/{workspace}/{project}/{run}?cursor=N. Each connection owns one database connection and checks current membership and expiry on every read. A repeatable-read transaction pairs the plan revision and task state with ordered event pages. Reconnect with the last received sequence, or start at zero on reload. Each event carries a kind and task references. Prompts, results and configuration stay out of this stream. The final report requires a separate authorized request.

The browser watches the latest planned run on load and the locally launched run thereafter. The graph groups tasks by longest dependency depth. The list exposes all dependencies without horizontal navigation. The server polls every 600 ms while active. Connection pooling, fan-out and capacity limits remain for scale testing. Budgets are US cents. Actual spend has no ledger yet.

## Project files

PostgreSQL serializes uploads on the project row. Each reservation precedes a MinIO write at a workspace/project/source UUID key. A content digest identifies duplicates inside one project. A worker locks one row with SKIP LOCKED and verifies the bytes before parsing. The Linux subprocess has CPU, wall time and address-space limits and a cleared environment. It is not a security sandbox. When a PDF page has images and no text, Poppler renders the page at a maximum dimension of 1800 pixels and Tesseract performs local English OCR. Network retrieval and code execution are disabled in parsers. PDF locations refer to pages. Office locations refer to XML package parts. CSV and plain text retain the file as a single location.

On deletion the API clears extracted text and queues object removal. The worker removes the row after removal succeeds. Abandoned reservations become cleanup candidates after 15 minutes. This assumes an unversioned bucket, with backups and replicas outside the deletion guarantee. The screen lists 100 recent versions. Each source retries independently with exponential backoff capped at five minutes. Reads stop after five failures. Deletion retries until storage confirms removal. Add operational alerts before shared deployment.

## Retrieval

The CPU encoder uses the sentence-transformers/all-MiniLM-L6-v2 ONNX export, attention-mask mean pooling and L2 normalization. Each project has a separate embedded Qdrant directory. Stable IDs derive from the source UUID and passage location. Text stays in PostgreSQL. The worker purges vectors before removing a deleted source. Read queries lock ready rows, restrict candidate IDs to authorized current passages, and recheck scope. A filesystem lock serializes local Qdrant access. This is a single-host configuration.

Chunks overlap by 96 characters and respect page boundaries. Hybrid reranking uses cosine similarity, inverse document frequency coverage and term saturation. Numeric query terms require literal evidence. The local tokenizer truncates at 256 tokens, so unusually dense passages can lose semantic context. A relevance threshold selects up to three passages or abstains. Thresholds cannot guarantee factual support.

## Memory

Migration 014 stores notes in PostgreSQL. The API checks membership, project, user or shared policy, source status, expiry and session at read time. Only the creator can correct or forget a note, with optimistic revision checks. Session logout removes session notes. Expired records become unavailable immediately and are swept at sign-in. Chat revalidates up to five selected revisions for each request. There are no memory embeddings to invalidate. Previous model responses can retain information after forgetting.

## Research collection

The admin-approved reader makes at most six GETs to a fixed HTTPS host. Titles cannot supply paths or query strings. Redirects, compressed responses, non-HTML content and bodies over 2 MB are rejected. Three concurrent batches per process and a six-second I/O limit constrain public reads. Exact normalized text duplicates share one excerpt. Lexical overlap ranks sentences locally. The first version covers English Wikipedia only, so articles share a publisher and may repeat the same primary source. Treat all text as unverified. No model or tool receives it. PostgreSQL stores project-scoped notebook snapshots, checksums and collection dates separately from chat and memory.

## Claim checks

Migration 016 binds a claim to one project notebook. The API compares sentences after whitespace, terminal period and decimal normalization. A changed single figure in otherwise identical text counts as counterevidence. Multi-number disagreements are ambiguous. Each citation records a zero-based article index, the exact quote and Python character offsets into its stored excerpt. The UI links to the excerpt in the current notebook. No status confers established truth. Lexical matches can miss paraphrases, qualifiers outside a quote or different time periods. Human review remains necessary.

## Visual workflows

Migration 017 stores append-only project graphs. The API publishes all 25 node types, accepted input types and named outputs. A graph accepts up to 100 nodes and 200 links. Validation rejects unknown fields, duplicate edges, incompatible types, unbounded coordinates and cycles. Loop is an explicit node. Disconnected drafts are allowed while editing. Project locks serialize revision comparisons and identical retries reuse the latest revision. One canvas per project. Browser undo history holds 50 edits. Restore copies a snapshot forward and leaves older revisions intact.

## Durable execution

Migration 018 stores a project execution pinned to an immutable revision and local model. A partial unique index permits one active run per project. The dispatcher submits each execution ID to Temporal with duplicate reuse denied. The worker checkpoints outputs in PostgreSQL. Temporal retries activities and waits five seconds between approval checks. Only opaque IDs and state labels are sent to workflow history on the normal path. A reviewer decision is immutable per node. Every activity rechecks the owner's current role. The file and its checkpoint commit together. A crash before an agent checkpoint may repeat a local inference. Activity retries cannot create a second saved file.

The local runtime accepts Manual, Agent, LLM, Condition, Review, Authorization and Save file. A condition checks for its instruction text in the incoming output. A rejected decision terminates execution. The compiler rejects unsupported adapters before dispatch. Drafts can still use all 25 node types.

## Scheduled workflows

Migration 019 pins a five-field numeric cron schedule to a project, revision, IANA zone and owner. croniter evaluates local wall times. UTC round trips exclude gaps, and fold zero selects the first repeated local minute. The Temporal dispatcher locks due rows and their projects with SKIP LOCKED, rechecks permissions and records a unique UTC tick alongside the enqueue and next due instant in the same transaction. Each late batch produces one history entry. A worker outage longer than a minute can skip the backlog or request one catch-up. Active work wins over catch-up. A revoked owner causes an automatic pause.

## Document Studio

Migration 020 stores optimistic, append-only TipTap JSON revisions and author IDs. An editor can restore any of the most recent 20 versions as a draft. Citation blocks reference immutable project notebook excerpts. Text-only cells support up to 320 characters, eight columns and 500 rows. Merged cells are rejected. Total JSON is bounded to 500 KB.

Migration 021 stores private export payloads with a digest of a random user-bound ticket. The URL fragment is read in the browser and submitted via POST. Every retrieval checks expiry, the requesting account and live membership. Expired rows are ineligible immediately and purged on subsequent export creation. Word and PDF repeat the first table row. Markdown keeps page breaks as comments. PDF uses standard Latin fonts.

## Financial model

Migration 022 stores immutable assumption sets. All amounts are hypothetical whole INR, receipts and fixed costs stay constant, and all hires start in month one. Each monthly closing balance feeds the next opening balance. Positive net burn divides opening cash to give remaining months. Nonpositive cash takes precedence over no burn. Five scenarios vary monthly cost per hire from −20% to +20%. User labels are written as text. Formulas use fixed references only.

## Data exploration

The browser sends a bounded CSV or first XLSX worksheet for in-memory profiling. The display uses the whole dataset. Evaluation drops rows without labels and splits the selected numeric predictors before fitting median imputation, standard scaling and Ridge or logistic regression. Classification uses stratification. MLflow stores metrics, preprocessing parameters, library version and split indices in project-specific SQLite and local artifacts. Migration 023 stores the result and dataset fingerprint. Raw files and estimator binaries are not retained. Keep the tracking directory private and include it in the deployment backup plan. Runs require the original dataset to reproduce.

## Presentation Studio

Each approval inserts a separate outline and records the reviewer. The API checks project ownership of both references at save and export. Native PowerPoint charts embed the same cash and hiring series as the Excel model. Changes in a downloaded file stay local.

## Code Studio

The API stores up to 48 virtual text files per project. It serializes writes on the project and compares author-specific draft tokens, base revisions and exact text on approval. History shows 30 versions. Monaco and its worker load from the web build. A user and project keyed tab cache recovers input before server autosave. Local suggestions accept a single fenced replacement and require review. Files never map to host paths.

## Isolated Python execution

The API records single-use actor requests and limits each project to six per minute and one active job. A separate worker claims queued jobs with SKIP LOCKED, checks current membership, reads the immutable version and passes it over stdin after inspecting resource settings. No workspace mounts, host environment or network. One nonroot container, half a CPU, 128 MiB, 16 processes, 4 seconds and 16 KiB combined output. The worker removes containers in a finally block. A host crash may require operator cleanup. Approvals expire after 10 seconds in queue and orphaned results expire after 45 seconds. Output remains private to the requesting member. Never include credentials in source.

## GitHub review

Installation tokens are requested for one repository per project. Preview uses read access and checks each path component. Publication claims one actor-bound preview and checks the base twice. A new branch receives a commit referencing the reviewed head. No base updates or merges. The database logs the commit and PR identifiers. Manually inspect publishing or inspect states after interruptions before any retry. The base may move after the last check. Review the final PR before merging.

## Integration Hub

Operator-managed credentials stay outside the repository and database. Grant generations reject stale requests. Configuration fingerprints invalidate consent on rotation. Signed webhook delivery IDs are unique within each project. HTTP reads have a one MiB response budget, a 12 second deadline and one transient retry. Credential denial disables the grant. Phase 4 tests use a real PostgreSQL source and authenticated deliveries. Other providers use fixtures.

## Agent marketplace

Each workspace owns a package series per role. Only allowlisted tool names, memory policy, format and curated instructions enter manifests. The local model is selected on install. A workspace lock and expected agent revision prevent concurrent overwrites. Each change appends an immutable Agent Studio revision. Running jobs retain their original pins.
