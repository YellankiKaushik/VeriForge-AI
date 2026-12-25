# VeriForge AI — Deep Technical Architecture

This document records the original design baseline. The project was previously developed as LakeGuard AI. Historical design terminology remains below. See [the as-built architecture](docs/architecture-as-built.md) and [branding exceptions](docs/branding.md) for current implementation details.

## As-built release update

The worker publishes verified Silver and physical sales Gold with source snapshot lineage. The transactions are separate and recovery reconciles each intent. [Architecture diagrams](docs/architecture-as-built.md), [Gold decision](docs/adr/ADR-011-physical-gold.md), and [backup runbook](docs/runbooks/backup-restore.md) describe the implemented boundaries. Capacity results apply to synthetic local tests only.

**LG-ARCH-001 | v0.3 | Expanded draft target design | 2026-12-24**

System release: planned 0.1.0. Repository: proposed `lakeguard-ai`. Classification: public design, synthetic data only. Owner: project maintainer (user); technical/security/operations ownership provisionally same maintainer. This is the normative target architecture. As-built application status and verification now live in `docs/evidence/integration.md`, `AUDIT_TRACEABILITY.md` and `ELEMENT_RECORDS.md`. Capacity, backup/restore, release-wide assessment and full worker restart evidence remain incomplete. All design paths, limits and contracts below remain proposed unless explicitly attributed to upstream documentation. `[EVIDENCE]` identifies an evidence requirement.

## 0. Document governance
Audience: developers, data engineers, reviewers and operators. This is the master docs-as-code baseline. Revision 0.3 adds design records and resolves contract ambiguities. Foundation approved. Update this document and ADRs alongside behavior changes; record actual versions, commit hashes, test results and deviations. Use REQUIRED, CONDITIONAL, EVIDENCE, OWNER, DECISION, RISK, TBD and N/A markers as in the supplied template. Never commit secrets or real customer data.

## 1. Executive technical overview
LakeGuard is a local-first data reliability control plane for small data teams. It accepts CSV/JSON datasets, preserves source bytes, profiles and validates records, investigates incidents using specialized model agents, simulates bounded repairs and publishes verified data to real Apache Iceberg tables. Users see run status, quality counts, incidents, approvals and historical snapshots in a professional web UI.

The application is a modular Python backend with a separate durable worker process and a Next.js frontend. SQLite stores operational metadata, job state and approvals; a separate SQLite database stores LangGraph checkpoints; PyIceberg uses a SQL catalog and local warehouse. DuckDB performs deterministic analysis, PyArrow handles typed data and Pandera or equivalent explicit checks enforce contracts.

Three runtime LLM agents investigate, propose and report; deterministic code owns routing, validation, execution and authorization. Ollama and OpenAI-compatible adapters are optional, independently configured from Codex. Without a model the application remains functional in clearly labeled rule-only mode. No model can execute arbitrary SQL, shell commands or writes.

## 2. Problem, goals, scope and constraints
Bad data can silently corrupt analytics; manual diagnosis and remediation consume engineering time. BG-001 demonstrate an autonomous end-to-end run; BG-002 show accountable human governance; BG-003 demonstrate real Iceberg time travel. Success requires reproducible tests and a real demo, not screenshots alone. TG-001 preserve every source row disposition; TG-002 recover pending approvals after restart; TG-003 prevent duplicate publication. Scope: CSV and flat JSON arrays, multiple datasets, manual/scheduled/folder triggers, quality checks, incident review, snapshot comparison, CSV export and SQL-based aggregate reports. Non-goals: enterprise SaaS, distributed compute, arbitrary code generation/execution, production CDC, automatic inference of missing business values. OLake integration is stretch. Deadline from prior discussion is Dec 27, 2026 23:59 IST; verify original campaign terms separately. Assumptions ASM-001 local filesystem and Python/Node available; ASM-002 synthetic data; ASM-003 model access optional. Hardware, OS and API budget TBD at Phase 0.

## 3. Stakeholders and architecture drivers
Maintainer owns delivery, operator owns approval decisions, data engineer owns contracts, reviewer owns acceptance. AP-001 deterministic policy outranks agent output; enforce in executor tests. AP-002 raw data immutable by application convention; hash on ingest and verify on read. AP-003 every external side effect has a stable operation ID and reconciliation. AP-004 evidence over claims; CI and demo outputs establish implementation. AP-005 local-first and minimal dependencies; exceptions require ADR.

## 4. Requirements baseline
All FRs originate from agreed project scope, owner maintainer, priority P0 unless marked P1. Preconditions: initialized workspace and authenticated local operator; dataset runs require registered contract. Failures must produce typed errors and audit events, never silently publish. Inputs and outputs are detailed in sections 8–12.

| ID | Requirement / acceptance criterion | Component | Test |
|---|---|---|---|
| FR-001 | Upload CSV/JSON; store SHA256 and immutable raw file; reject malformed/oversize input | ING | T01 |
| FR-002 | Profile row count, nulls, duplicates, schema and invalid values; reproducible results | DQ | T02 |
| FR-003 | Exact duplicate removal; preserve disposition and reconcile counts | DQ | T03 |
| FR-004 | Multiple independent datasets and durable jobs; no cross-dataset writes | JOB | T04 |
| FR-005 | Three distinct model roles with typed outputs and visible execution provenance | AI | T05 |
| FR-006 | Risky repair pauses; approve/reject/edit with persisted decision; restart safe | GOV | T06 |
| FR-007 | Independent verification blocks invalid publication | EXEC | T07 |
| FR-008 | Actual Iceberg snapshot write, query historical version and compare | LAKE | T08 |
| FR-009 | Scheduled and watched-folder triggers with deduplication | JOB | T09 |
| FR-010 | UI shows live backend counts, run events, approvals and snapshots | UI | T10 |
| FR-011 | SQL aggregation, report and CSV export | DQ/UI | T11 |
| FR-012 | Repeated job or crash around commit does not duplicate data | LAKE/JOB | T12 |
| FR-013 | Model unavailable: explicit degraded mode, safe deterministic processing | AI | T13 |
| FR-014 | P1 OLake connector reads replicated table metadata, no source writes | ING | T14 |

NFR-PERF-001 target 100k rows / 25 MB per input, deterministic pipeline under 30 s on recorded reference machine; API metadata reads p95 <500 ms at 5 concurrent clients. NFR-SEC-001 no unauthorized publish or secret logging. NFR-REC-001 process restart recovery within 60 s excluding human wait/model calls; backup RPO 24 h/RTO 30 min. NFR-SCALE-001 two concurrent dataset processing slots, one publisher; NFR-MNT-001 lockfiles and typed interfaces; NFR-OBS-001 every run has correlation ID and terminal or waiting state. All are unmeasured targets. Trace FRs through component IDs, tests above, ADRs in §29 and run metrics in §19.

## 5. System context and boundaries
```mermaid
flowchart LR
  U[Local operator] --> UI[Web UI]
  F[CSV JSON inbox] --> LG
  subgraph LG[LakeGuard trust boundary]
    UI --> API[FastAPI]
    API --> DB[(Operational SQLite)]
    W[Worker] --> DB
    W --> CP[(Checkpoints)]
    W --> L[(Iceberg warehouse)]
  end
  W --> M[Optional model provider]
  L --> C[Analytics consumer]
```
External systems: operator browser, local source files, optional model provider via HTTPS or loopback, optional OLake read-only connector. Boundary crossings: browser/API authenticated, uploads untrusted, model responses untrusted, warehouse accessible only through application ports. No tenant isolation claim.

## 6. Solution strategy
[DECISION] Evaluate ETL Genie first (MIT upstream declaration); inspect pinned commit, license, tools.py, agent.py, requirements, file handling, tests and baseline execution in isolated workspace. Reuse only audited useful functions, not global mutable paths or unrestricted tools. Preserve notices and record provenance in THIRD_PARTY_NOTICES.md. If baseline fails or coupling is excessive after 45 minutes, assemble libraries directly. FastAPI full-stack template is a reference, not a mandatory fork: its React/Vite/PostgreSQL choices differ from selected Next.js/SQLite. Use Python 3.12 and Node 22 as proposed baselines; resolve compatible exact versions and lock in Phase 0. Dependencies: LangGraph + SQLite checkpointer, PyIceberg SQL catalog + PyArrow, DuckDB, Pandera, FastAPI/Pydantic, SQLAlchemy/Alembic, Next.js/TypeScript/Tailwind/shadcn, pytest/Playwright. Verify license and supported versions from upstream; monthly review and patch updates through CI. No Redis/Kafka/Spark required.

## 7. High-level architecture
```mermaid
flowchart TB
  UI[CTR-01 Next.js] --> API[CTR-02 FastAPI]
  API --> DB[(CTR-04 SQLite)]
  W[CTR-03 Worker] --> DB
  W --> G[LangGraph]
  G --> Q[Quality engine]
  G --> A[Agent adapters]
  G --> P[Policy and executor]
  P --> I[(CTR-05 Iceberg)]
  G --> S[(Checkpoint DB)]
```
Presentation depends on API contracts; application services depend on domain ports; adapters implement ports, never reverse. API enqueues work asynchronously; worker owns pipeline execution. SQLite/raw/warehouse are critical; model is degradable; UI failure does not stop jobs. Shared storage is local disk, not network filesystem.

## 8. Detailed component design
All components owned by maintainer, repository `lakeguard-ai`, deployed in API or worker unless UI. Shared controls: typed inputs, scoped dataset IDs, no raw secrets in logs, bounded execution, correlation IDs, unit/integration tests, no direct UI database access. Default processing limit 25 MB, 100k rows, 200 columns; reject beyond limit. Worker has two processing slots and serialized commits; resource targets §16. Common recovery §17 and runbooks §23. Exact maximum tested capacity TBD.

| ID / path | Purpose, inputs → outputs | State, dependencies, failure behavior |
|---|---|---|
| CMP-API `backend/api/` | HTTP validation/auth, upload/run/approval commands → typed responses | Operational DB; no ETL in request thread; 409 on conflicts, 503 on unavailable DB |
| CMP-ING `backend/ingestion/` | Parse uploaded bytes → raw manifest, typed staging Arrow | Hash and atomic rename, generated paths, reject invalid encoding/schema, never overwrite source |
| CMP-DQ `backend/quality/` | Contract + Arrow → profile, violations, row dispositions | Per-run DuckDB in-memory connection, parameterized SQL, deterministic checks; parse failures quarantine/block |
| CMP-JOB `backend/jobs/` | Schedule, inbox, API commands → durable run lease | SQLite transaction claim, heartbeat, bounded retries; no duplicate active run per dataset |
| CMP-AI `backend/agents/` | Redacted metrics and allowed operations → typed diagnosis, proposal, summary | Provider adapter, 30 s request timeout, max 2 attempts; invalid response blocked or rule-only fallback |
| CMP-GOV `backend/governance/` | Proposal + policy + base revision → allow/require approval/deny | Immutable proposal hash, versioned policy, approval row; stale approval invalidated |
| CMP-GRAPH `backend/orchestration/` | Run ID → graph checkpoints and state transitions | Durable checkpointer keyed by run ID; interrupts before side effects; reconcile on restart |
| CMP-EXEC `backend/execution/` | Authorized operation plan → staged candidate + verification | Allowlisted typed operations only; compare input/output hashes, no model SQL; failure blocks commit |
| CMP-LAKE `backend/lakehouse/` | Verified candidate → actual Iceberg snapshot and manifest | SQL catalog, local warehouse, single publisher; reconcile commit by run ID before retry |
| CMP-UI `frontend/` | API data → operator views and commands | Browser state only; poll active runs; show errors, empty states, real metrics; no fabricated data |
| CMP-OBS `backend/observability/` | Lifecycle events → logs, counters, audit | Append-only application audit, no raw values; fail closed on critical audit write failure |

Business rules: BR-001 exact duplicate means all canonical typed business columns equal, excluding provenance fields; preserve first stable source ordinal. BR-002 never invent missing values. BR-003 invalid rows require approved quarantine if contract marks them critical. BR-004 verification recomputes rules and counts independently. BR-005 only approved policy/version/input hash combination may execute. BR-006 no source mutation. Configuration, security, observability and recovery inherited from §§13,17,19,26; component-specific tests map to §4.

## 9. Runtime architecture
```mermaid
stateDiagram-v2
  [*] --> QUEUED
  QUEUED --> RUNNING
  RUNNING --> WAITING_APPROVAL
  WAITING_APPROVAL --> QUEUED: approved
  WAITING_APPROVAL --> REJECTED: rejected
  RUNNING --> VERIFYING
  VERIFYING --> PUBLISHING: passed
  VERIFYING --> FAILED: failed
  PUBLISHING --> SUCCEEDED
  RUNNING --> RETRY_WAIT: transient failure
  RETRY_WAIT --> QUEUED
  RUNNING --> FAILED: permanent failure
  PUBLISHING --> RECOVERY_REQUIRED: ambiguous commit
```
Normal flow: register source, create run, claim lease, ingest, profile and validate, investigate, propose, simulate, policy gate, execute, independently verify, publish, report. Clean inputs bypass unnecessary model repair. Approval path: persist proposal first; graph interrupts with proposal ID; worker releases processing slot but retains dataset reservation. API records decision and resume intent atomically; worker resumes same thread_id using Command(resume=decision_id). Interrupt node can restart from beginning, so no non-idempotent side effects before interrupt. Edited proposal creates new revision, simulation and approval. Rejection terminal, no publication. Expired approvals become rejected after 24 h. Model failure safe fallback only for known operations; unknown issues remain blocked.

Concurrency: one worker process, two processing slots, one publisher lock, one active run per dataset including waiting approval. SQLite WAL, foreign keys, busy timeout 5 s, short BEGIN IMMEDIATE transactions for claim and decisions; no model or file I/O inside DB transaction. Worker heartbeat every 10 s, lease 60 s; restart reconciles expired jobs before reclaim. Use per-run staging directories. No distributed transaction across catalog, checkpoint and operational DB: write publication intent first, commit Iceberg with snapshot property `lakeguard.run_id` and `lakeguard.operation_id`, then record snapshot. On uncertain result reload catalog and inspect snapshots; follow the V3 publication reconciliation protocol; absence of a match alone never authorizes retry. Disable snapshot expiration in MVP. API idempotency key scoped to actor+route, store request hash and response for 7 days; mismatch 409. Input fingerprint dataset+raw hash+contract version+pipeline version; rerun requires explicit new revision, not blind append.

## 10. API and interface architecture
Base `/api/v1`, JSON except multipart upload and CSV export. Local session required for all except health. Cursor pagination default 25 max 100; UTC ISO timestamps, UUID strings, snake_case fields. Mutations require CSRF token and Idempotency-Key where specified; 30 s upload, 5 s metadata request target. Rate limit proposed 60 requests/min per session, 10 mutations/min; 429 Retry-After. Owner CMP-API. All endpoints return standard error `{ "error": {"code":"CONFLICT","message":"Safe message","correlation_id":"uuid","details":[]} }`. 400 malformed, 401 unauthenticated, 403 denied, 404 missing, 409 stale/conflict, 413 size, 422 schema, 429 throttled, 503 unavailable. No stack traces.

| ID | Method/path | Input → output / status |
|---|---|---|
| API-001 | POST /session | local bootstrap credential → session cookie, 204 |
| API-002 | DELETE /session | revoke → 204 |
| API-003 | POST /datasets | name, contract → dataset_id, 201 |
| API-004 | GET /datasets | cursor → dataset summaries, 200 |
| API-005 | POST /datasets/{id}/uploads | multipart file → upload_id, sha256, 201 |
| API-006 | POST /datasets/{id}/runs | upload_id, contract_version → run_id, status, 202 |
| API-007 | GET /runs/{id} | → state, counts, timestamps, provenance, 200 |
| API-008 | GET /runs/{id}/events | cursor → ordered events, 200 |
| API-009 | GET /approvals | status,cursor → proposals, 200 |
| API-010 | POST /approvals/{id}/decision | decision, revision, proposal_hash, reason → state, 202 |
| API-011 | GET /datasets/{id}/snapshots | cursor → snapshot IDs as strings, counts, timestamps, 200 |
| API-012 | GET /datasets/{id}/compare | from_snapshot,to_snapshot → counts and differences, 200 |
| API-013 | GET /runs/{id}/report | → quality and SQL aggregates, 200 |
| API-014 | GET /datasets/{id}/export | snapshot_id → CSV, 200 |
| API-015 | PUT /datasets/{id}/schedule | enabled, interval_seconds → schedule, 200 |
| API-016 | GET /health/live and /health/ready | → health, 200/503 |
| API-017 | GET /runs | dataset_id,status,cursor → run summaries, 200 |

Example decision: `{"decision":"approve","revision":1,"proposal_hash":"sha256:example","reason":"Reviewed quarantine"}`. Edit uses typed replacement operations and returns new pending proposal. API-003/005/006/010/015 require idempotency. Validate resource IDs and ownership server-side. OpenAPI generated from Pydantic; export and diff in CI; additive changes only within v1. UI client generated or typed against schema. No arbitrary query endpoint.

## 11. Messaging architecture
No external broker. SQLite `jobs` is durable at-least-once work queue; `run_events` append-only ordered by per-run sequence; `resume_intents` transactional handoff. Event envelope: event_id UUID, run_id, seq integer, event_type, schema_version=1, occurred_at UTC, correlation_id, redacted payload. Types run.queued, profile.completed, agent.completed, approval.requested, approval.decided, verification.failed, snapshot.committed, run.failed. Retain 30 days minimum, no raw rows. Retry max 3 total attempts, delays 2/4 s plus jitter; only transient I/O/provider errors. Failed jobs are logical dead-letter state; manual replay creates audited attempt after reconciliation. Add optional fields only; consumers ignore unknown fields.

## 12. Data architecture
Operational SQLite is authoritative for datasets, contracts, jobs and decisions; raw files authoritative for source bytes; Iceberg catalog authoritative for committed snapshots; checkpoint DB authoritative for graph continuation. Reports are derived. Bronze immutable raw, Silver validated full replacement per dataset version, Gold SQL aggregate report (optional actual Gold table after Silver MVP). No cross-table atomicity claim.
```mermaid
erDiagram
 DATASETS ||--o{ CONTRACTS : versions
 DATASETS ||--o{ UPLOADS : receives
 DATASETS ||--o{ RUNS : owns
 RUNS ||--o{ JOBS : executes
 RUNS ||--o{ PROPOSALS : produces
 PROPOSALS ||--o{ APPROVALS : receives
 RUNS ||--o{ RUN_EVENTS : emits
 RUNS ||--o{ PUBLICATIONS : commits
```
Physical schema proposal (UUID TEXT PK unless specified; timestamps UTC TEXT; required unless `?`; FK enforced):

| Table | Columns and constraints |
|---|---|
| datasets | id, name UNIQUE, created_at, active_contract_version, status |
| contracts | id, dataset_id FK, version INT, schema_json, policy_json, hash; UNIQUE(dataset_id,version) |
| uploads | id, dataset_id FK, sha256, raw_path, bytes INT, format, created_at; UNIQUE(dataset_id,sha256) |
| runs | id, dataset_id FK, upload_id FK, contract_id FK, fingerprint UNIQUE, status, counts_json?, mode, created_at, finished_at?, error_code? |
| jobs | id, run_id FK, kind, state, attempts INT, available_at, lease_until?, lease_owner?, heartbeat_at? |
| proposals | id, run_id FK, revision INT, operations_json, input_hash, policy_hash, proposal_hash, simulation_json; UNIQUE(run_id,revision) |
| approvals | id, proposal_id FK UNIQUE, actor_id, decision, reason, decided_at, proposal_hash |
| resume_intents | id, run_id FK, approval_id FK UNIQUE, state, created_at |
| publications | id, run_id FK, operation_id UNIQUE, table_identifier, expected_base_snapshot?, snapshot_id?, state, candidate_hash |
| run_events | id, run_id FK, seq INT, event_type, payload_json, occurred_at; UNIQUE(run_id,seq) |
| schedules | id, dataset_id FK UNIQUE, enabled BOOL, interval_seconds INT, next_due_at |
| idempotency_keys | actor_id, route, key, request_hash, response_json, expires_at; composite PK(actor_id,route,key) |
| sessions | id_hash PK, actor_id, expires_at, last_seen_at |

Index jobs(state,available_at), runs(dataset_id,created_at), events(run_id,seq), schedules(enabled,next_due_at); partial unique active dataset run index over queued/running/waiting/verifying/publishing/retry/recovery states. CHECK nonnegative counts/attempts and enumerated states. Use Alembic migrations; backup before upgrade, test fresh and prior schema. SQLite catalog and checkpoints managed by their libraries, not hand-edited. Warehouse paths generated from dataset UUID; use fixed Iceberg field IDs, typed Arrow schema, snapshot IDs as strings in JS. Initial schema explicit; schema changes require new contract and approval. Use overwrite for complete dataset versions, never append retry. Historical comparison uses actual snapshot scan. Quarantine Parquet and disposition manifest contain source ordinal and reason. Invariant raw_rows = duplicate_rows + quarantined_rows + published_rows for successful run, categories disjoint; missing counts can overlap duplicates and are separately reported. No automatic deletion of snapshots/raw during challenge; explicit workspace purge only after backup/confirmation. Operational logs 30 days; idempotency 7 days; backups 7 days. Data lineage: raw hash → run/contract → candidate hash → snapshot ID → report.

## 13. Security architecture
Local single-operator only, bind 127.0.0.1; no public exposure. Generate bootstrap secret at setup, exchange for random session token stored hashed; HttpOnly SameSite=Strict cookie, CSRF token on mutations, 8 h absolute/30 min idle expiry, logout revokes. Secure cookie when HTTPS; loopback HTTP exception only. No MFA/SSO in MVP. Operator can upload/run/approve/read/export; worker service can claim and execute authorized plans; agents have read-only redacted context and no credentials. UI/API cannot directly modify warehouse. Local OS user is trusted administrator; audit is not tamper-proof against that user. External provider TLS verified; at-rest encryption relies on OS encrypted disk (verify before real data). Secrets in ignored `.env` or OS secret store; rotate by revoking sessions and replacing provider key. Never copy secrets to worktrees by default.

| Threat | Control | Test |
|---|---|---|
| THR-001 prompt injection in cells | SEC-001 no raw cell instructions, typed allowlist, deterministic policy | malicious cell fixture |
| THR-002 path traversal | SEC-002 generated paths, resolve under root, reject symlinks | traversal upload |
| THR-003 SQL/command injection | SEC-003 parameterized SQL, allowlisted identifiers, no shell tools | injection fixture |
| THR-004 approval replay/tamper | SEC-004 hash/revision CAS, actor and expiry checks | stale approval |
| THR-005 resource exhaustion | SEC-005 upload/row/column/queue limits, timeouts | oversized input |
| THR-006 secret/PII leakage | SEC-006 redacted logs/model context, synthetic default | log scan |
| THR-007 supply chain | SEC-007 lockfiles, license review, dependency/secret scans | CI |
| THR-008 CSV formula injection | SEC-008 neutralize formula-leading cells in spreadsheet-safe export | export fixture |

Audit actor/action/resource/time/result/correlation ID for upload, run, policy decision, approval, commit, export and restore. Reject archives, pickle, arbitrary URLs, remote file paths and unbounded JSON nesting. No CORS wildcard; same-origin proxy. Scan with pip-audit, npm audit, secret scanner and static analysis; critical findings block release; high findings reviewed before release. Public deployment, penetration testing, compliance certification N/A until separate review.

## 14. Privacy and data protection
Synthetic data only for demo. Raw and quarantine may contain sensitive values if user imports real data; do not do so in MVP. Send only counts, column types and redacted rule IDs to external model; opt-in provider use, no row values. Local storage residency is user's machine; external provider processing terms TBD. Export/purge entire workspace available as operator procedure, not granular data subject workflow. No regulatory compliance claim.

## 15. Infrastructure and deployment
Local dev and isolated CI use synthetic fixtures. No production cloud, Kubernetes, DNS or HA. Proposed Compose services `web`, `api`, `worker`; shared `/var/lib/lakeguard` volume for API/worker, not web. Bind web 127.0.0.1:3000; API internal 8000; Ollama optional host loopback 11434 via explicitly configured reachable adapter (container host networking differs by OS; verify). Outbound HTTPS 443 only to selected provider. Nonroot containers, pinned base images after resolution, health probes, read-only root where feasible, writable data volume. Native development alternative documented §27. Recreate deployment after draining jobs; migrations before startup; no public ingress. Compose and env examples version-controlled; no cloud IaC state.

## 16. Scalability and performance
Reference workload target 5 concurrent UI clients, 2 active processing jobs, 100k rows/file, 25 MB/file, 200 columns, 100 queued jobs, 5 GB workspace soft cap. API 1 process, worker 1 process, 2 slots, 1 publisher; proposed 4 CPU/8 GB total excluding model. DuckDB memory cap 512 MB per job, threads 2; temporary disk under workspace. Local model RAM TBD. No autoscaling or distributed SQLite. Scale vertically first; future PostgreSQL + object storage + distributed workers requires ADR and concurrency tests. No cache. Measure p50/p95/p99, elapsed pipeline time, peak RSS, disk and errors using recorded hardware and fixture; results TBD. Stop intake at queue/disk cap with 429/503.

## 17. Reliability and resilience
| ID | Failure / detection | Recovery |
|---|---|---|
| FM-001 worker crash / stale heartbeat | reclaim expired lease after reconciliation; resume checkpoint |
| FM-002 provider timeout/invalid output | bounded retry, rule-only mode or blocked incident |
| FM-003 malformed input | reject/quarantine, no retry |
| FM-004 SQLite busy/unavailable | short retry; readiness fails; no publish without audit intent |
| FM-005 ambiguous Iceberg commit | inspect snapshot operation ID, finalize or block |
| FM-006 stale approval | reject 409; new simulation and revision |
| FM-007 disk full | stop intake, preserve raw/metadata, operator frees space |
| FM-008 verification failure | no publish, retain candidate and incident |

Connect timeout 5 s, provider request 30 s, 2 model attempts, run compute deadline 120 s excluding approval; no uncontrolled loops. Circuit breaker after 3 provider failures, cooldown 60 s, one probe; rule-only safe path. Per-dataset isolation and bounded queue; drop optional narrative before essential validation. Single host outage stops system; no HA or network partition tolerance claimed. Restart target 60 s; actual TBD.

## 18. Backup, restore and disaster recovery
Daily and pre-upgrade cold backup: stop intake, drain or checkpoint worker, stop all writers, copy complete workspace including raw, warehouse, catalog, operational DB and checkpoint DB to timestamped encrypted destination; hash manifest, retain 7 days. Do not copy only live SQLite main file. Restore into separate directory, verify hashes, run SQLite integrity checks, open catalog and historical snapshots, reconcile pending intents, start API/worker, run smoke test, then switch workspace. Preserve absolute warehouse paths or explicitly migrate catalog metadata with tested procedure. RPO 24 h/RTO 30 min targets; test and record actuals. Credential compromise: stop service, revoke sessions/keys, inspect audit, restore known-good state if needed. Region outage N/A local deployment.

## 19. Observability architecture
Structured JSON logs: timestamp, severity, service, event, correlation_id, run_id, error_code, duration_ms; no raw data, prompts or secrets. DEBUG local only, INFO lifecycle, WARN degradation, ERROR failures. Metrics: runs_total by status, run_duration_seconds, queue_depth, oldest_job_age_seconds, worker_heartbeat_age_seconds, approval_age_seconds, validation_failures_total, rows_raw/duplicate/quarantined/published, provider_errors_total, publication_recovery_total, disk_free_bytes. Avoid run IDs as metric labels; use logs for detail. Trace correlation through API, job, graph and commit; distributed tracing optional. Liveness process responds; readiness checks DB/migrations/storage and worker heartbeat for job intake; provider failure degraded not fatal. UI dashboard shows real events. Alerts: heartbeat >30 s RB-001; provider failures ≥3 RB-002; ambiguous commit RB-003; disk free <1 GB RB-004; approval age >24 h RB-005.

## 20. Service-level engineering
SLO-001 metadata p95 <500 ms at stated workload; SLO-002 100% successful runs reconcile counts; SLO-003 zero unapproved risky writes; SLO-004 restart recovery <60 s in fault tests; SLO-005 ≥99% scheduled jobs begin within 60 s when worker running and capacity available, measured over 100 synthetic triggers. Human wait excluded from processing latency. Error budget for SLO-005 one missed trigger per 100; correctness/security have zero tolerance. No contractual SLA or 24/7 uptime promise. Actual measurements TBD.

## 21. Testing and quality engineering
Pytest unit tests for parsers, rules, policy, operation schemas, state transitions; integration tests with real SQLite/checkpointer/PyIceberg warehouse in temporary directories; provider stub only for deterministic CI, separate real-provider smoke test. Playwright browser tests for upload→approval→publish→history. T01–T14 in §4; additionally kill worker before/after Iceberg commit, after approval commit and before resume; verify no duplicate publication. Reject malformed files, stale approvals, path traversal, prompt injection, formula exports, oversized payloads, schema drift, empty inputs and provider outage. Migration test from previous schema; backup/restore test; benchmark synthetic 100k rows. Target 80% coverage on domain/policy/executor, all critical branches tested. Quality gate: lint/typecheck/build, unit/integration/E2E, no critical vulnerabilities, actual snapshot evidence, README/runbooks, no fabricated metrics. Evidence `docs/evidence/` with command, timestamp, commit, environment and result; actual results TBD.

## 22. CI/CD and release engineering
GitHub Actions PR pipeline: locked dependency install → Ruff/typecheck → pytest → frontend lint/typecheck/build → Playwright → dependency/secret scans → evidence artifact. Least-privilege token read-only; no secrets in untrusted PR jobs. Main branch protected if available; review and squash merge. Tag v0.1.0 only after acceptance. Local release via Compose recreate, backup first, smoke tests after. Roll back code to previous tag only if schema compatible; otherwise restore matched backup, disclose data loss since backup. No automated production deploy. SBOM and signed images future; generate dependency inventory now.

## 23. Operations and production support
RB-001 stale worker: stop new intake, inspect heartbeat/logs, restart worker, reconcile leases. RB-002 provider outage: check config/connectivity, switch explicit rule-only mode, retry only safe jobs. RB-003 ambiguous publication: freeze dataset, inspect intent and actual snapshot summaries, reconcile unique matching commit; never blind retry. RB-004 disk pressure: stop intake, backup, remove only approved temporary artifacts, verify free space. RB-005 approval expired: mark rejected, preserve audit, create fresh run/proposal if needed. RB-006 restore: follow §18 and record verification. Owner maintainer; no on-call SLA. Incident record includes severity, impact, timeline, root cause and corrective actions.

## 24. Scheduled and background processing
Poll jobs every 2 s; schedules every 10 s; interval minimum 60 s. Folder watcher polls every 5 s, accepts only stable files (same size/mtime across two polls), copies into raw store, hashes, never deletes source. Schedule uniqueness dataset+due timestamp; coalesce missed intervals to one run after downtime; audit skipped intervals. No new run for dataset with pending approval; defer and show reason. Worker shutdown stops claims and completes or checkpoints current work. Jobs max 3 attempts, permanent failures terminal. Manual trigger uses same queue.

## 25. External dependencies and integrations
DEP-001 LangGraph durable workflow; DEP-002 PyIceberg catalog and snapshots; DEP-003 DuckDB SQL; DEP-004 PyArrow typed arrays; DEP-005 FastAPI/Pydantic HTTP contracts; DEP-006 Next.js UI; DEP-007 Ollama or OpenAI API optional; DEP-008 ETL Genie candidate reuse; DEP-009 OLake optional read-only integration. Links §47. Exact versions/license inventory and upstream health TBD Phase 0. No model credentials required for baseline. Provider interface `invoke(role, redacted_context, output_schema) -> typed result`; adapters enforce timeout and token limits. No remote connector URL supplied by agents.

## 26. Configuration management
Defaults < environment < explicit operator settings (nonsecret only); validate at startup. Proposed variables: LG_DATA_DIR=./var; LG_HOST=127.0.0.1; LG_API_PORT=8000; LG_MAX_UPLOAD_MB=25; LG_MAX_ROWS=100000; LG_MAX_COLUMNS=200; LG_WORKER_SLOTS=2; LG_QUEUE_LIMIT=100; LG_MODEL_PROVIDER=rules; LG_MODEL_NAME unset; LG_MODEL_BASE_URL unset; LG_MODEL_API_KEY secret optional; LG_BOOTSTRAP_SECRET secret generated; LG_APPROVAL_TTL_SECONDS=86400; LG_LOG_LEVEL=INFO. Reject unsafe host binding by default. `.env.example` placeholders only; no secrets in Git. Config changes audited; restart required for provider/storage settings.

## 27. Local development guide
Phase 0 inspect OS, Git, Python, Node, Docker, free disk, optional Ollama. Create repo, copy starter docs, initialize Git. Codex must create scripts and verify commands before marking them working. Proposed native commands after implementation: `uv sync --locked`; `uv run alembic upgrade head`; `uv run python -m lakeguard.cli init`; `uv run uvicorn lakeguard.api:app --host 127.0.0.1 --port 8000`; separate terminal `uv run python -m lakeguard.worker`; frontend `npm ci` then `npm run dev`. Compose alternative `docker compose up --build`. Tests `uv run pytest`, `npm run lint`, `npm run build`, `npx playwright test`. These are target commands, not currently executable from this documentation bundle. Codex must provide OS-specific setup and actual smoke output.

## 28. Repository and source-code architecture
```text
lakeguard-ai/
  AGENTS.md
  README.md
  docs/DEEP_TECHNICAL_ARCHITECTURE.md
  docs/adr/  docs/evidence/  docs/runbooks/
  backend/lakeguard/{api,domain,ingestion,quality,jobs,agents,governance,orchestration,execution,lakehouse,observability}/
  backend/migrations/
  frontend/{app,components,lib,tests}/
  tests/{unit,integration,e2e,fixtures}/
  scripts/  compose.yaml  pyproject.toml  uv.lock
  .env.example  .gitignore  THIRD_PARTY_NOTICES.md
```
Domain imports no infrastructure; ports and schemas owned by integration lead. Paths in §8 are logical module shorthand under backend/lakeguard. Separate worktrees own disjoint modules; integration lead owns shared schema/migrations and merge order. No generated runtime data committed.

## 29. Architecture decision records
| ADR | Decision / alternative / consequence |
|---|---|
| ADR-001 | Modular monolith + worker vs microservices: less deployment overhead, single-host limits |
| ADR-002 | SQLite vs PostgreSQL: local simplicity, serialized writes; migrate for distributed use |
| ADR-003 | LangGraph vs custom orchestration: checkpoint/interrupt support; replay-safe nodes required |
| ADR-004 | PyIceberg vs simulated versioning: actual snapshots; catalog recovery complexity |
| ADR-005 | Typed repair DSL vs arbitrary agent code: bounded actions; less flexibility |
| ADR-006 | Next.js vs Streamlit: product UX, extra integration cost |
| ADR-007 | Evaluate ETL Genie vs blindly fork: reuse evidence first, timebox 45 min |
| ADR-008 | Full dataset overwrite vs incremental append: predictable versions, higher storage cost |
| ADR-009 | Local-only auth vs enterprise SSO: manageable MVP, no public deployment |
| ADR-010 | Rules fallback vs mandatory paid API: usable offline, explicit non-agent mode |
All proposed, owner maintainer, approval pending Phase 0; revisit when requirements change.

## 30. Risks, limitations and technical debt
RISK-001 starter incompatible (high impact/medium likelihood): timebox and fallback. RISK-002 model hallucination (high/high): typed operations and independent verification. RISK-003 commit ambiguity (high/medium): snapshot reconciliation tests. RISK-004 deadline scope (high/high): cut stretch features first. RISK-005 hardware limits (medium/unknown): benchmark and rules fallback. RISK-006 local security (high if exposed): loopback only. RISK-007 licensing (medium/unknown): pinned provenance review. Owner maintainer for all; review each phase. Debt TD-001 single-host storage, TD-002 no tenant isolation, TD-003 no distributed tracing, TD-004 no automated snapshot expiration, TD-005 no production CDC; defer to post-MVP.

## 31. Capacity and cost engineering
No paid infrastructure required for local rule-only mode; electricity/storage costs not estimated. Optional model API cost = input tokens × provider input rate + output tokens × output rate, divided by rate unit; log token counts and configure max 3 role calls per run, 2 attempts each, 2k output tokens/call, user-defined daily budget. No API spend without opt-in. Local model resource needs measured at Phase 0. Warehouse growth roughly raw + candidate + retained versions + quarantine; monitor actual bytes, stop at cap. Do not claim zero cost for external API.

## 32. Migration and upgrade strategy
Alembic forward migrations, backup first, CI test fresh and upgrade. Pin dependencies; update one group at a time; rerun snapshot/checkpoint compatibility tests. Drain pending graph runs before incompatible graph changes or retain graph version per run. No zero-downtime guarantee. For future PostgreSQL migration export/import operational rows and verify counts/FKs; Iceberg catalog migration separate ADR.

## 33. Decommissioning strategy
Disable schedules, stop intake, drain/cancel runs with audit, export reports and snapshot manifest, backup workspace, revoke credentials, remove containers and confirmed data directory only after explicit operator approval. Verify no lingering processes/secrets. Never delete source inbox files.

## 34. AI/ML architecture extension
Supervisor is deterministic LangGraph routing, not an unrestricted autonomous planner. Investigation agent receives profile, rule violations and contract metadata; returns `Diagnosis{issue_ids, hypotheses, evidence_refs, confidence}`. Remediation agent receives diagnosis and allowlisted operation catalog; returns `Proposal{operations, rationale, evidence_refs}`. Reporting agent receives verified counts and decisions; returns `Report{summary, limitations}`. Confidence is model self-report, not calibrated probability. Reject unknown fields and unsupported evidence IDs. No raw rows, SQL execution, shell, network browsing or credential access. Model prompts versioned; record provider/model/prompt version, latency, token usage and result mode. Evaluation fixtures cover injection, hallucination, unsupported operations, malformed JSON and outage. Real model test required before claiming multi-agent runtime; stub and rule-only mode labeled. No training/fine-tuning/vector database required.

Repair DSL: `drop_exact_duplicates` (automatic on staging), `normalize_whitespace` (only approved contract columns), `quarantine_by_rule` (approval for critical rules), `cast_column` (approval if lossy or schema-changing). Each operation has op_id, type, rule_id?, column?, typed parameters. Never allow arbitrary predicates, SQL or code. Simulation computes candidate hash, row counts, affected ordinals and rule outcomes. Policy evaluates risk independently; unsupported operation denied. Approval binds proposal hash, input hash, contract/policy version and candidate hash. Execution repeats deterministic simulation and compares hashes; mismatch invalidates approval. Graph state stores IDs and artifact references, not entire datasets. Maximum one revision cycle automatically; further changes require operator. No hidden chain-of-thought stored; only concise evidence-based outputs.

## 35. Multi-tenant SaaS extension
[N/A] Single operator, single workspace. No tenant isolation or billing. Future requires separate threat model, authorization, database partitioning and load tests.

## 36. Frontend architecture extension
Next.js App Router, TypeScript, Tailwind/shadcn; same-origin API proxy. Routes `/`, `/datasets`, `/datasets/[id]`, `/runs/[id]`, `/approvals`, `/lakehouse`, `/settings`. Overview shows actual run counts and quality metrics; dataset page upload/contract/schedule; run page event timeline and agent provenance; approval page before/after counts, operation diff, approve/reject/edit; lakehouse page snapshot history and comparison; settings provider status and policy. Use typed API client, server pagination, poll active run every 2 s with backoff; stop on terminal state. No optimistic approval success; handle 409 refresh. Accessible keyboard controls, labels, focus, contrast, responsive layout; dark/light optional. Loading/empty/error states mandatory. No fake charts or hardcoded demo metrics. Browser tests verify actual backend changes.

## 37. Mobile architecture extension
[N/A] No native app. Responsive web only.

## 38. Data platform extension
Source adapters expose `discover/read/manifest`; CSV/JSON first, OLake read-only stretch. Contract defines field types, nullability, uniqueness, ranges and schema policy. Missing values measured per column; exact duplicate count computed after canonical parsing; invalid business values tracked by rule; freshness from ingestion timestamp, not fabricated source timestamp. SQL reports use fixed queries (e.g. count by status and sum valid numeric amount). Bronze raw immutable; Silver actual Iceberg full dataset version; Gold derived aggregate report or optional table. Snapshot time travel uses PyIceberg scan by snapshot ID; compare row counts and stable business keys when contract defines them, otherwise multiset hashes. Schema evolution and rollback require approval; historical query is read-only. No automatic snapshot expiration; storage cap. Data lineage and reconciliation §12. OLake integration must not be claimed unless real replicated table read is tested.

## 39. Compliance and control mapping
No certification claim. Map integrity to SEC-003/004 and T07/T12; privacy to SEC-006 and log scan; accountability to audit and approval tests; availability to restart/restore tests. Evidence pending. Real customer data and public deployment require separate legal/security review.

## 40. Troubleshooting guide
UI unavailable: check web/API health and port conflicts. Run stuck: inspect status, lease and approval inbox; never manually edit DB. Model errors: verify provider/model config and switch explicit rules mode. Snapshot missing: RB-003. Invalid schema: inspect contract and source profile, create approved contract revision. Disk full: RB-004. Dependency install failure: record OS/version, resolve lockfile in Phase 0, do not silently downgrade. Logs correlated by run ID.

## 41. Operational readiness review
Pending gates: baseline install, real ETL, approval restart, actual snapshot time travel, duplicate commit fault test, UI E2E, dependency/license scan, backup/restore, README and real demo. Each gate requires evidence path, commit and maintainer signoff. No release until critical gates pass; stretch features may be deferred explicitly.

## 42. Architecture quality review
Strengths expected: deterministic safety, traceable decisions, real versioned data, modular boundaries. Unverified: throughput, model accuracy, cross-platform setup, security and recovery. Review architecture against FR/NFR after each milestone; record deviations and rationale. Do not label target as implemented.

## 43. Open questions
Q-001 OS/RAM/CPU/disk and Docker availability; Q-002 provider/model/API budget; Q-003 ETL Genie reuse viability and pinned commit; Q-004 exact dependency compatibility; Q-005 original challenge eligibility and submission rules; Q-006 contract semantics for sample datasets. Resolve Q1–4 in Phase 0; maintainer verifies Q5 before submission.

## 44. Architecture decision summary
ADR-001–010 in §29 are proposed baseline. Key commitments: local-first, deterministic policy, real Iceberg, durable approval, reusable upstream code with attribution. Changes require documented rationale and maintainer approval when scope/security affected.

## 45. Risk summary
Highest priorities RISK-002,003,004: unsafe agent proposals, ambiguous commits, scope/deadline. Mitigate through allowlist, crash tests and vertical-slice delivery. Risk status open until evidence exists.

## 46. Technical debt summary
TD-001–005 deferred intentionally; no claim of enterprise readiness. Revisit after working MVP and user feedback. Track debt in GitHub issues with owner and acceptance criteria.

## 47. References
Research consulted 2026-12-24: upstream documentation and public repository descriptions, not executed code.
- ETL Genie: https://github.com/Nithya656/etl-genie — candidate MIT repository, CSV ETL tools and agent workflow; inspect actual license and commit.
- LangGraph interrupts: https://github.com/langchain-ai/docs/blob/main/src/oss/langgraph/interrupts.mdx — persistent interruption/resume; node replay caveat.
- LangGraph checkpointing: https://langchain-ai.github.io/langgraph/reference/checkpoints/
- PyIceberg API: https://py.iceberg.apache.org/api/ — append/overwrite snapshot properties; validate selected catalog and version locally.
- FastAPI template: https://fastapi.tiangolo.com/project-generation/ — reference scaffold, not selected wholesale.
- Codex worktrees: https://learn.chatgpt.com/docs/environments/git-worktrees
- Codex instructions: https://learn.chatgpt.com/docs/agent-configuration/agents-md
Additional implementation references (not independently checked in this research pass): https://github.com/apache/iceberg-python ; https://duckdb.org/docs/ ; https://pandera.readthedocs.io/ ; https://nextjs.org/docs ; https://ui.shadcn.com/ ; https://docs.ollama.com/ ; https://github.com/datazip-inc/olake ; https://openai.com/api/pricing/ ; https://docs.pytest.org/ ; https://playwright.dev/docs/intro .

## 48. Appendices — implementation and demonstration
Phase 0 (45–60 min): inspect environment, evaluate upstream, choose reuse, pin dependencies, create evidence and ADRs. Phase 1: deterministic vertical slice CSV→profile→clean→report with tests. Phase 2: real Iceberg two versions, snapshot comparison, crash reconciliation. Phase 3: LangGraph roles and approval persistence; real provider smoke. Phase 4: background queue/schedule/folder and multi-dataset isolation. Phase 5: UI integrated against actual API. Phase 6: hardening, E2E, restore, docs and submission evidence. Parallelize only after shared contracts fixed; integration lead merges in dependency order. Estimated 15–23 focused hours is planning estimate, not guarantee. Cut OLake, Gold table, copilot and advanced visuals before core tests.

Demo fixture: 10 sales rows, two exact duplicates, one distinct missing customer ID; after dedup 8, quarantine 1 after approval, publish 7. Second clean version produces another actual snapshot; compare old/new. Add customers dataset and scheduled trigger. Restart during approval and show resume. Reject a separate proposal and prove no new snapshot. Show actual SQL aggregate and CSV export. Record real Codex prompt/result screenshot with date/time if campaign requires; verify original campaign rules, do not fabricate evidence. 

Documentation definition of done: all 0–48 sections present at design baseline, actual code references, exact versions, measured capacity, test evidence, security review and recovery evidence remain pending. Codex must update master index and split detailed API schemas, ADRs, runbooks and evidence into docs subdirectories as implemented. This draft is sufficient to start engineering, not an approved production architecture.

## v0.2 normative supplements
Read `IMPLEMENTATION_CONTRACTS.md` for expanded contracts, algorithms, schema refinements and acceptance tests. Where explicit refinements conflict with earlier defaults (notably snapshot reconciliation and intentional rerun revisions), the supplement governs. Read `REVIEW_AND_RELEASE.md` for template coverage, remaining evidence and challenge gates. Both are required inputs to Codex. This remains a draft target design.

## V3 precedence
`V3_ENGINEERING_SPEC.md` resolves conflicts in this master and V2 contracts; `ELEMENT_RECORDS.md` and `AUDIT_TRACEABILITY.md` supplement them. All are proposed until tested.
