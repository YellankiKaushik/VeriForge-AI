# Technical element records — as-built review

The [final handover](docs/evidence/final-handover.md) records the provider redirect boundary, fixed verification SQL, recovery diagnostics, checkpoint type allowlist and keyboard accessibility changes. The corresponding [release records](docs/components/handover-elements.md) preserve the 37-question format.

The VeriForge AI workspace and release tooling have a [37-question record](docs/components/rebrand-elements.md). The generated [interface inventory](docs/components/as-built-inventory.md) lists actual routes, dependencies, physical tables, indexes and literal event sites. Regenerate it with `python scripts/export-element-inventory.py` in the backend environment. Field-level request schemas are in [OpenAPI](docs/interfaces/openapi.json). Individual event retention and redaction policies remain incomplete.

## Release update

[Release element records](docs/components/release-elements.md) cover Gold publication, queued cancellation and backup. [Physical schema](docs/database-schema.sql) and [OpenAPI](docs/interfaces/openapi.json) provide generated field references. The full per-endpoint, per-table and per-event template review remains partial.

The release evidence update replaces stale statements below for catalog-commit recovery, worker queue boundaries, backup/restore, checkpoint recovery, Gold publication and accessibility. Updated rows point to their tests and evidence. Per-route field/error matrices and individual table/event records remain open; generated OpenAPI and DDL are references, not substitutes for that review.

These records were rechecked against the source, configuration, migrations, tests, ADRs and evidence present at release baseline `5aba6f13d0108071471b4d5fda3b320a92751e3c`. A source link identifies implementation; evidence links identify exercised behavior. The review is **partial**: individual endpoints, database columns, event payloads, permission assignments and failure matrices are not fully inventoried. Bounded queue, upload, backup, restore and accessibility results are now recorded, but they do not establish production capacity or complete accessibility conformance. Unknown or unmeasured values are marked TBD with the reason and owner. Security scanners and adversarial checks were not run.

Shared evidence: [API catalogue](docs/api.md), [database layout](docs/database.md), [final release evidence](docs/evidence/final-release.md), [local runbook](docs/runbooks/local-development.md), and [requirement ledger](AUDIT_TRACEABILITY.md). Final evidence reports 75 passed in the permitted backend test selection, lint/format, frontend lint/typecheck/build, standard and provider-outage Playwright workflows, bounded capacity and backup/restore checks, and actual local Ollama calls. Security assessment remains NOT_TESTED.

## API — HTTP command admission

| Question | As-built answer / evidence |
|---|---|
| 01. What is it? | FastAPI app factory and routes in [api/app.py](backend/veriforge/api/app.py). |
| 02. Why does it exist? | Admit local operator commands and expose persisted run, quality, approval, audit, and Iceberg results. |
| 03. Who owns it? | Integration owner; a named individual maintainer is TBD because repository metadata names only the role. |
| 04. What is its responsibility? | Session, dataset, upload, schedule, run, approval, report, audit, snapshot, compare, and export HTTP routes. |
| 05. What is explicitly outside its responsibility? | Quality processing, agent inference, approval execution, and Iceberg writes run in the worker path, not in the request handler. |
| 06. What are its inputs? | Typed request models in [api/schemas.py](backend/veriforge/api/schemas.py); `docs/api.md` lists routes. Complete per-endpoint field/error matrix is TBD — integration owner. |
| 07. What are its outputs? | Pydantic responses and persisted HTTP errors; full endpoint-by-endpoint response/error inventory is TBD — integration owner. |
| 08. What systems depend on it? | Next.js UI and local operator clients; the worker consumes durable commands from SQLite. |
| 09. What does it depend on? | FastAPI, Pydantic, SQLAlchemy, SQLite, local filesystem, and lakehouse query services; exact pins are in [pyproject.toml](backend/pyproject.toml) and [uv.lock](backend/uv.lock). |
| 10. What data does it own? | It writes sessions, idempotency keys, datasets/contracts, uploads, runs/jobs, approvals, schedules and audit rows in operational SQLite; complete column mapping is TBD — persistence owner. |
| 11. What interfaces does it expose? | Implemented route list in [docs/api.md](docs/api.md); typed schemas in `backend/veriforge/api/schemas.py`. Route-specific OpenAPI field/error review remains TBD — API owner. |
| 12. How does it behave at runtime? | Validates requests, enforces session/CSRF on mutations, applies idempotency, persists commands, and returns run state; worker performs long work. |
| 13. How is it configured? | [Settings](backend/veriforge/config.py): data root `var`, loopback `127.0.0.1:8000`, 25 MiB upload default, `rules` provider, 30 s agent timeout. Other environment combinations are not all exercised. |
| 14. How is it secured? | Loopback-only bind validation, bootstrap-secret login, hashed session/CSRF tokens, origin and CSRF checks, constant-time secret/hash comparisons, request limits and rate limits are implemented in `config.py`, `api/security.py`, and `api/app.py`. No scan is claimed. |
| 15. What permissions does it require? | Process access to configured operational SQLite and local data paths; OS account ACLs and least-privilege deployment profile are TBD — operations owner. |
| 16. How is sensitive data handled? | Upload bytes remain local; audit payloads are purpose-built. Full field-by-field log, error and response redaction review is TBD — security owner. |
| 17. How does it handle concurrency? | SQLite WAL, 5 s busy timeout and `BEGIN IMMEDIATE` on critical mutations; rate limiter is in-process. Multi-process API concurrency is not tested. |
| 18. How does it handle duplicate operations? | Dataset creation, upload, run admission and approval decisions use durable idempotency records; schedules use transactional upsert and run fingerprints. Session/schedule HTTP replay semantics need endpoint-by-endpoint review. |
| 19. What happens when dependencies fail? | Readiness reports DB/worker status and HTTP routes return typed failures; exhaustive dependency/error mapping is TBD — API owner. |
| 20. What happens when it crashes? | Durable DB commands remain available to worker recovery; API-specific crash/restart behavior has no dedicated acceptance test — API owner. |
| 21. What are its timeout policies? | Agent timeout is configurable 1–60 s; no general API request or upload wall-clock timeout is configured — API owner to define. |
| 22. What are its retry policies? | Client mutations carry idempotency keys; automatic HTTP retries are not implemented. |
| 23. How is it monitored? | `/health/live`, `/health/ready`, durable `run_events` and `audit_events`; no metrics exporter is implemented. |
| 24. What metrics prove it is healthy? | Readiness reports operational DB and worker heartbeat; request latency/error-rate metrics are TBD — observability owner. |
| 25. What alerts exist? | No alert delivery is implemented; local operator must inspect readiness and event state. Alert rules/owner are TBD — operations owner. |
| 26. What are its performance targets? | Configured input cap is 25 MiB/100,000 rows/200 columns; API latency targets and component budget are unmeasured — integration owner. |
| 27. What is its maximum tested capacity? | `tests/test_capacity.py` accepts exactly 25 MiB and rejects one byte over; this is an input boundary check, not a throughput result. |
| 28. How does it scale? | Single-host loopback service with one local worker process; horizontal scaling is not implemented. |
| 29. How is it tested? | [API/security tests](tests/test_api_security_and_admission.py); whole-suite result in `docs/evidence/integration.md`. |
| 30. How is it deployed? | Local PowerShell scripts start/stop API, worker and UI; see [local runbook](docs/runbooks/local-development.md). |
| 31. How is it rolled back? | No release rollback procedure has been exercised; DB migration compatibility and rollback plan are TBD — release owner. |
| 32. How is its data recovered? | Consistent SQLite/raw/warehouse/checkpoint backup and staged restore are tested by `tests/test_backup_restore.py`; restore requires the recorded root path. See [backup evidence](docs/evidence/backup-restore.md). |
| 33. What operational runbook covers it? | `docs/runbooks/local-development.md` covers local startup/shutdown and diagnosis; incident and restore runbooks are absent. |
| 34. What known limitations exist? | Local single-host MVP; no API-level deadlines, alert delivery, release rollback, or complete endpoint/error contract inventory. |
| 35. What technical debt exists? | Per-endpoint input/output/error records, multi-process behavior, ACLs, request metrics and tested migration rollback remain open. |
| 36. What architectural decisions created it? | [ADR-001](docs/adr/ADR-001-modular-monolith.md), [ADR-002](docs/adr/ADR-002-sqlite-state-ownership.md), [ADR-009](docs/adr/ADR-009-local-only-provider-boundary.md), [ADR-010](docs/adr/ADR-010-host-runtime-and-locks.md). |
| 37. What open questions remain? | Per-endpoint field/error matrix, API deadlines, OS ACL/security verification, and API/migration rollback evidence remain TBD — API/integration/operations owners. |

## ING — immutable input ingestion

| Question | As-built answer / evidence |
|---|---|
| 01. What is it? | CSV/flat-JSON parser and content-addressed local raw storage in [ingestion/parser.py](backend/veriforge/ingestion/parser.py) and [storage.py](backend/veriforge/ingestion/storage.py). |
| 02. Why does it exist? | Preserve accepted source bytes and parse bounded, typed input for deterministic processing. |
| 03. Who owns it? | Integration owner; named individual maintainer is TBD in repository metadata. |
| 04. What is its responsibility? | Validate source format/shape, hash, persist immutable bytes, and associate upload metadata with a dataset. |
| 05. What is explicitly outside its responsibility? | It does not rewrite source bytes or publish an Iceberg table. |
| 06. What are its inputs? | CSV or JSON upload bytes; dataset ID; current contract is applied by quality processing. |
| 07. What are its outputs? | Upload ID, SHA-256, byte count, format, root-relative raw path and parsed rows. |
| 08. What systems depend on it? | DQ pipeline, run worker, watched-folder intake and upload/report screens. |
| 09. What does it depend on? | Python standard library, local filesystem and PyArrow downstream; versions in `backend/pyproject.toml`. |
| 10. What data does it own? | Per-dataset `inbox-raw/<dataset UUID>/raw/<sha256>.<format>` bytes plus upload metadata in SQLite. Retention/garbage collection is not implemented. |
| 11. What interfaces does it expose? | `parse_csv`, `parse_json`, `parse_source`, `store_raw_bytes`, `write_artifact`; HTTP upload contract is in `docs/api.md`. |
| 12. How does it behave at runtime? | UTF-8 strict parse; rejects nested JSON, duplicate fields, ragged rows, schema drift and non-finite JSON; writes via same-directory temporary file and rename. |
| 13. How is it configured? | `VERIFORGE_MAX_UPLOAD_BYTES` defaults to 25 MiB; parser bounds default to 100,000 rows and 200 columns. |
| 14. How is it secured? | Generated hash names, relative paths, symlink checks, no client path use, file-size limits and raw hash verification are implemented; no security scan is claimed. |
| 15. What permissions does it require? | Read uploaded stream/folder and write configured data root; OS ACL review and service identity are TBD — operations owner. |
| 16. How is sensitive data handled? | Source bytes are stored locally and are not intended for model context; retention, encryption-at-rest and full log review are TBD — security/data owner. |
| 17. How does it handle concurrency? | Content-addressed writes handle same-content collision checks; DB admission uses SQLite transactions. Concurrent filesystem stress beyond tests is unmeasured. |
| 18. How does it handle duplicate operations? | Per-dataset SHA-256 upload lookup returns an existing upload; run fingerprint prevents repeated automatic admission. |
| 19. What happens when dependencies fail? | Parser returns coded `IngestionError`; failed filesystem reads/validation do not admit a run. Exhaustive OS failure behavior is TBD. |
| 20. What happens when it crashes? | A temporary partial file is removed in `finally`; DB/raw-file cross-resource recovery and orphan cleanup are not implemented. |
| 21. What are its timeout policies? | Byte/row/column limits exist; parser and storage wall-clock deadlines are not configured — ingestion owner. |
| 22. What are its retry policies? | No automatic upload retry; clients may resubmit idempotently. Watched-folder polling retries eligible files on later ticks. |
| 23. How is it monitored? | Accepted/deduplicated uploads create audit events; no ingestion metrics exporter is implemented. |
| 24. What metrics prove it is healthy? | Stored byte/hash/format and result counts are queryable; throughput and latency metrics are absent. |
| 25. What alerts exist? | No alert system; invalid and failed intake statuses are observable in local worker output/state. |
| 26. What are its performance targets? | Limits: 25 MiB, 100,000 rows, 200 columns; throughput and p95 are TBD — data owner. |
| 27. What is its maximum tested capacity? | Upload tests accept exactly 25 MiB and reject one byte over; parser tests accept 100,000 rows/200 columns and reject the next row/column. Sustained throughput is unmeasured. |
| 28. How does it scale? | Local filesystem and single-host worker; no distributed object store or multi-host ingestion. |
| 29. How is it tested? | [quality/ingestion tests](tests/test_quality_pipeline.py), [API upload tests](tests/test_api_security_and_admission.py), and [folder tests](tests/test_scheduling_intake.py). |
| 30. How is it deployed? | Runs in local API/worker processes via `scripts/start-dev.ps1`; optional folder paths use `VERIFORGE_WATCHED_FOLDERS`. |
| 31. How is it rolled back? | No automatic raw-file deletion/rollback; an operator stop procedure exists, but data rollback/retention is TBD. |
| 32. How is its data recovered? | Raw source bytes and their stored paths are included in the tested consistent backup/restore; orphan cleanup remains unimplemented. |
| 33. What operational runbook covers it? | [local-development.md](docs/runbooks/local-development.md) documents uploads/folders; no ingestion incident/retention runbook exists. |
| 34. What known limitations exist? | Only CSV and flat JSON; no nested JSON, streaming parser, retention policy, encrypted storage, or boundary-capacity evidence. |
| 35. What technical debt exists? | Orphan-file reconciliation, full retention model, large-file tests, upload deadlines and OS ACL records. |
| 36. What architectural decisions created it? | [ADR-001](docs/adr/ADR-001-modular-monolith.md), [ADR-002](docs/adr/ADR-002-sqlite-state-ownership.md), [ADR-010](docs/adr/ADR-010-host-runtime-and-locks.md). |
| 37. What open questions remain? | Retention duration, encryption/ACL posture, max validated file and orphan repair are TBD — data/operations owners. |

## DQ — deterministic profiling and cleaning

| Question | As-built answer / evidence |
|---|---|
| 01. What is it? | Deterministic contract parser, profile and row disposition engine in [quality/engine.py](backend/veriforge/quality/engine.py). |
| 02. Why does it exist? | Produce reproducible typed candidates and explicit duplicate, candidate and review dispositions before approval/publication. |
| 03. Who owns it? | Data engineering/integration owner; named individual maintainer is TBD. |
| 04. What is its responsibility? | Apply immutable contract field types/rules, detect missing/invalid values, profile counts, remove exact duplicates and report row disposition. |
| 05. What is explicitly outside its responsibility? | It does not infer policy with a model, approve quarantine or publish tables. |
| 06. What are its inputs? | Parsed source bytes/rows and typed `DatasetContract`; contract schema in [domain/contracts.py](backend/veriforge/domain/contracts.py). |
| 07. What are its outputs? | `ExecutionReport`, typed candidate rows and row-level dispositions; export helpers are in [quality/export.py](backend/veriforge/quality/export.py). |
| 08. What systems depend on it? | Worker, AI context builder, governance simulation, independent verification and Lakehouse publication. |
| 09. What does it depend on? | Python, Pydantic contracts, parser and PyArrow conversion; DuckDB is used by independent verification. |
| 10. What data does it own? | Per-run report/counts and generated candidate/quarantine artifacts; report fields are in `domain/contracts.py`; DB/report column inventory remains open. |
| 11. What interfaces does it expose? | `run_quality_pipeline`, `arrow_schema`, `candidate_table`, `candidate_csv_bytes`, `quarantine_csv_bytes`. |
| 12. How does it behave at runtime? | Assigns source ordinals, flags missing/invalid values without silent coercion, removes exact duplicate rows, and enforces `raw = duplicate + unique` before review disposition. |
| 13. How is it configured? | Contract controls fields/types/nullability/rules; parser bounds are 100,000 rows and 200 columns. No separate runtime rule config is present. |
| 14. How is it secured? | Deterministic bounded input and typed contract checks; model output does not execute in this module. Threat testing is not claimed. |
| 15. What permissions does it require? | In-memory processing and worker access to the selected raw upload/artifact root; no isolated OS account profile is documented. |
| 16. How is sensitive data handled? | Synthetic fixtures are used in evidence; aggregate context is passed to agents. Full report/export redaction policy is TBD — data/security owner. |
| 17. How does it handle concurrency? | Per-run in-memory processing; worker queue limits one active run per dataset. Parallel stress and memory limits are unmeasured. |
| 18. How does it handle duplicate operations? | Exact duplicate keys are deterministic and first source ordinal is retained; repeated run fingerprint is deduplicated by scheduler. |
| 19. What happens when dependencies fail? | Input/contract errors are coded and fail the run; row parse failures remain violations rather than silent casts. |
| 20. What happens when it crashes? | Durable run/job state supports worker restart before publication; mid-engine checkpointing is not implemented. |
| 21. What are its timeout policies? | No DQ wall-clock deadline is configured — data engineering owner. |
| 22. What are its retry policies? | No DQ-specific retry; failed job is marked failed and may be explicitly resubmitted with a new admission. |
| 23. How is it monitored? | Run report, row counts, events and artifacts; no DQ metrics exporter. |
| 24. What metrics prove it is healthy? | Actual counts, violation/profile values and independent candidate reconciliation; no live DQ health metric. |
| 25. What alerts exist? | None wired; run failure and report are visible in API/UI. |
| 26. What are its performance targets? | V3 input limits are configured; DQ latency/memory targets remain unmeasured — data owner. |
| 27. What is its maximum tested capacity? | The V3 fixture processes 10 source rows; parser boundaries are 100,000 rows/200 columns. The maximum processing throughput and memory use remain unmeasured. |
| 28. How does it scale? | Local single-host execution; worker uses two slots by default, with dataset admission serialization. |
| 29. How is it tested? | [quality pipeline tests](tests/test_quality_pipeline.py); integrated v1/v2 synthetic evidence in `docs/evidence/integration.md`. |
| 30. How is it deployed? | Worker path in local PowerShell startup; no independent DQ service. |
| 31. How is it rolled back? | Re-run from immutable raw source and contract; artifact cleanup/rollback semantics are not specified. |
| 32. How is its data recovered? | Recompute from immutable source and contract; the consistent backup test also validates stored operational records and lakehouse history. Artifact-scale recovery is unmeasured. |
| 33. What operational runbook covers it? | [local-development.md](docs/runbooks/local-development.md) covers run/report flow; no DQ incident runbook. |
| 34. What known limitations exist? | Exact rule semantics and numeric aggregation limits are not fully catalogued; only small fixtures were exercised. |
| 35. What technical debt exists? | Field/rule-level acceptance catalog, output retention, DQ deadlines and capacity/overflow testing. |
| 36. What architectural decisions created it? | [ADR-001](docs/adr/ADR-001-modular-monolith.md), [ADR-005](docs/adr/ADR-005-typed-repair-operations.md), [ADR-013](docs/adr/ADR-013-one-approval-disposition-per-row.md). ADR-005's evidence text still says no production executor; source has since added one and that ADR needs a separate update. |
| 37. What open questions remain? | Full rule/field semantics and capacity are TBD — data owner; artifact retention is TBD — operations owner. |

## JOB — durable scheduling and execution

| Question | As-built answer / evidence |
|---|---|
| 01. What is it? | Durable SQLite scheduler, folder intake and worker in [jobs/](backend/veriforge/jobs/) and [worker.py](backend/veriforge/jobs/worker.py). |
| 02. Why does it exist? | Execute persisted pipeline jobs without keeping data work in API requests. |
| 03. Who owns it? | Integration/operations owner; named individual maintainer is TBD. |
| 04. What is its responsibility? | Admit jobs, process runs, hold worker lock, schedule/folder poll, heartbeat, resume approval, verify and publish candidates. |
| 05. What is explicitly outside its responsibility? | It does not decide human approval; it loads and validates persisted decisions before continuation. |
| 06. What are its inputs? | Queued run/upload/contract records, schedule rows, watched folder binding and persisted approval resume intent. |
| 07. What are its outputs? | Durable run/job state, ordered run events, audit events, artifacts and publication records. |
| 08. What systems depend on it? | API readiness and admission, AI/DQ/GOV/EXEC/LAKE services, UI status views. |
| 09. What does it depend on? | Operational SQLite, local filesystem, LangGraph checkpoint DB, local provider and PyIceberg catalog. |
| 10. What data does it own? | Job state/attempts/lease/heartbeat, schedules, run outcomes and events; fields are in [persistence/models.py](backend/veriforge/persistence/models.py). |
| 11. What interfaces does it expose? | `LakeGuardWorker.run_once/run_forever`, `ScheduleService`, `FolderIntakeService`; command starts via `backend/veriforge/worker.py`. |
| 12. How does it behave at runtime? | Claims due jobs in SQLite transaction, runs two slots by default, heartbeats leases, ticks schedule/folders every 10 s and recovers stuck jobs after acquiring process lock. |
| 13. How is it configured? | `VERIFORGE_DATA_DIR`, provider/model/timeout, watched-folder JSON, API settings; interval range 60–31,536,000 s. |
| 14. How is it secured? | One process lock, generated storage paths, UUID dataset bindings, upload caps and no arbitrary model side effects; no security scan is claimed. |
| 15. What permissions does it require? | Read/write operational DB, raw/artifact/checkpoint/catalog/warehouse/runtime paths; OS ACL/service account review is TBD — operations. |
| 16. How is sensitive data handled? | Worker events use structured IDs/counts; agent context is constrained. Full log and artifact review remains TBD — security owner. |
| 17. How does it handle concurrency? | SQLite immediate transactions, dataset-active admission check, one OS worker lock and configurable worker slots; no multi-host worker support. |
| 18. How does it handle duplicate operations? | Input/contract fingerprint blocks duplicates; schedule coalesces missed intervals; content hash and folder signature prevent repeat intake; publication is idempotent. |
| 19. What happens when dependencies fail? | Job can fail; ambiguous publish or resume is marked `RECOVERY_REQUIRED`; no generic automatic job retry policy is implemented. |
| 20. What happens when it crashes? | Startup requeues non-publishing running work; publication-stage interruption freezes then reconciles; checkpointed approval can resume in new process. |
| 21. What are its timeout policies? | Lease is 60 s and heartbeat refresh interval 10 s; agent timeout 1–60 s. General job deadline is TBD — worker owner. |
| 22. What are its retry policies? | `attempts` and `RETRY_WAIT` fields exist, but current `_fail_job` marks failures terminal; bounded automatic retry schedule is TBD — worker owner. |
| 23. How is it monitored? | Local heartbeat JSON, durable job/run status, lifecycle/audit events and structured worker errors. |
| 24. What metrics prove it is healthy? | Heartbeat freshness and active job count; queue latency, throughput and error-rate metrics are absent. |
| 25. What alerts exist? | No alert delivery; operator checks readiness, heartbeat and `RECOVERY_REQUIRED`. |
| 26. What are its performance targets? | Queue limit is 100 pending jobs; two worker slots default. Throughput/p95/capacity goals are unmeasured — operations owner. |
| 27. What is its maximum tested capacity? | `tests/test_capacity.py` admits 100 queued jobs under eight concurrent submitter threads, detects seven duplicates, and rejects the next admission. Sustained load is unmeasured. |
| 28. How does it scale? | Single local worker with two slots and one host lock; horizontal scaling is not supported. |
| 29. How is it tested? | [scheduling/intake tests](tests/test_scheduling_intake.py), [worker tests](tests/test_worker.py), governance subprocess restart tests; integration evidence. |
| 30. How is it deployed? | `scripts/start-dev.ps1` starts API/worker/UI; `scripts/stop-dev.ps1` signals graceful stop. |
| 31. How is it rolled back? | Stop scripts wait for orderly worker shutdown; rollback of queued/running DB state or app versions is not specified. |
| 32. How is its data recovered? | Worker startup recovery reconciles pre/post-commit states; consistent backup/restore covers operational DB, checkpoint DB and Iceberg history. See crash and backup evidence. |
| 33. What operational runbook covers it? | [local-development.md](docs/runbooks/local-development.md); no separate crash/lease/restore playbook exists. |
| 34. What known limitations exist? | One host, SQLite, one worker lock; automatic retries and extended simultaneous workload/lease-expiry behavior are incomplete. |
| 35. What technical debt exists? | Automatic retry scheduling, queue metrics, sustained capacity and multi-hour lease behavior remain open; catalog-commit crash recovery and bounded capacity/restore now have tests. |
| 36. What architectural decisions created it? | [ADR-001](docs/adr/ADR-001-modular-monolith.md), [ADR-002](docs/adr/ADR-002-sqlite-state-ownership.md), [ADR-003](docs/adr/ADR-003-langgraph-sqlite-checkpoint.md), [ADR-010](docs/adr/ADR-010-host-runtime-and-locks.md). |
| 37. What open questions remain? | Retry thresholds/backoff, job deadlines, sustained queue scale and production restore objectives remain TBD — worker/operations owners. |

## AI — typed investigation, remediation and reporting

| Question | As-built answer / evidence |
|---|---|
| 01. What is it? | Typed provider adapter/runtime and LangGraph roles in [agents/](backend/veriforge/agents/) and [orchestration/](backend/veriforge/orchestration/). |
| 02. Why does it exist? | Explain deterministic evidence and propose bounded typed repairs while leaving authority with policy and humans. |
| 03. Who owns it? | AI/integration owner; named individual maintainer is TBD. |
| 04. What is its responsibility? | Investigator, remediator and reporter structured outputs plus execution provenance. |
| 05. What is explicitly outside its responsibility? | No raw SQL, shell, filesystem writes, credentials, approval authority or direct publication. |
| 06. What are its inputs? | `AgentContext` with issue IDs, aggregates, contract field names, allowlist and evidence refs; raw rows rejected by validation. |
| 07. What are its outputs? | `Diagnosis`, `RemediationProposal`, `AgentReport` and provider/model/mode/outcome provenance. |
| 08. What systems depend on it? | Worker and governance proposal builder; UI displays persisted provenance and report. |
| 09. What does it depend on? | LangGraph, LangChain/Ollama, Pydantic, local model runtime or deterministic rules provider. |
| 10. What data does it own? | Persisted per-role execution metadata/provenance and graph continuation state; operational run report is authoritative. |
| 11. What interfaces does it expose? | `AgentRuntime.invoke`, `build_agent_workflow`, provider protocol, and typed role schemas in `agents/schemas.py`. |
| 12. How does it behave at runtime? | Deterministic supervisor routes from profiler issue IDs; validates references, allowlists and structured outputs; rules default makes no model call. |
| 13. How is it configured? | Provider `rules` by default; optional `ollama` or `local-api`, model/URL and timeout from [config.py](backend/veriforge/config.py). |
| 14. How is it secured? | Loopback-only provider URLs, <=16 KiB context/output, constrained schemas and reference bounds; ADR-005/009/012. No scan is claimed. |
| 15. What permissions does it require? | No data-store write credentials; local provider network access only when configured. OS/network policy is not separately audited. |
| 16. How is sensitive data handled? | Context is built from rule IDs/aggregates/contract fields and excludes raw rows; complete prompt/log review remains TBD — security owner. |
| 17. How does it handle concurrency? | Async calls have per-call timeout; worker limits slots; provider throughput/parallel stress is unmeasured. |
| 18. How does it handle duplicate operations? | Inference has no attached external side effect and is not exactly-once; persisted proposal validation and publication idempotency apply later in the worker path. |
| 19. What happens when dependencies fail? | Calls return typed failure provenance after at most two attempts; provider errors do not surface raw exception text. |
| 20. What happens when it crashes? | Graph checkpoints persist state; approval flow resumes from SQLite in a new worker process. Partial model-call replay semantics are TBD. |
| 21. What are its timeout policies? | Runtime accepts 1–60 s; default config 30 s; local integration demonstration explicitly used 60 s. |
| 22. What are its retry policies? | One or two attempts only; unsafe/unknown-reference failures stop early. |
| 23. How is it monitored? | Agent provenance records role, provider, model, mode, latency, attempts, optional tokens and outcome. |
| 24. What metrics prove it is healthy? | Actual call outcomes and elapsed provenance; not a benchmark or continuous service metric. |
| 25. What alerts exist? | None wired; failed provider state appears in run/report. |
| 26. What are its performance targets? | Context/output cap and 60 s timeout; latency target and provider capacity are unmeasured — AI owner. |
| 27. What is its maximum tested capacity? | All three roles have actual local inference evidence for synthetic v1; maximum context size and throughput are not benchmarked. |
| 28. How does it scale? | Local process and configured worker slots; no remote provider or multi-host scaling. |
| 29. How is it tested? | [agent runtime tests](tests/test_agent_runtime.py); actual Ollama results and provider distinction in `docs/evidence/integration.md`. |
| 30. How is it deployed? | Runs with local worker; optional Ollama setup in [local runbook](docs/runbooks/local-development.md). |
| 31. How is it rolled back? | Switch provider to `rules` or stop worker; model rollback/version pin policy is TBD — AI owner. |
| 32. How is its data recovered? | SQLite checkpoints are included in consistent backup and restored in the isolated recovery test; checkpoint schema/version compatibility still requires matching application migrations. |
| 33. What operational runbook covers it? | `docs/runbooks/local-development.md` documents provider configuration; no model outage/runbook exists. |
| 34. What known limitations exist? | Real local Ollama path verified; local API adapter has test-double coverage only; provider quality and unavailable UI flow need broader evidence. |
| 35. What technical debt exists? | Broader fixtures, unavailable-provider browser test, model quality criteria and checkpoint compatibility policy. |
| 36. What architectural decisions created it? | [ADR-003](docs/adr/ADR-003-langgraph-sqlite-checkpoint.md), [ADR-005](docs/adr/ADR-005-typed-repair-operations.md), [ADR-009](docs/adr/ADR-009-local-only-provider-boundary.md), [ADR-012](docs/adr/ADR-012-context-constrained-agent-output.md). ADR-005's no-executor evidence text is stale. |
| 37. What open questions remain? | Output-quality thresholds and model/version compatibility policy remain TBD; provider outage fallback and checkpoint backup/restore have evidence. |

## GOV — approval policy and decision binding

| Question | As-built answer / evidence |
|---|---|
| 01. What is it? | Persistent proposal, decision and resume path implemented in [api/app.py](backend/veriforge/api/app.py), [jobs/worker.py](backend/veriforge/jobs/worker.py), and SQLite models. |
| 02. Why does it exist? | Require an operator decision for unresolved row dispositions before quarantine and publication. |
| 03. Who owns it? | Integration/governance owner; named individual maintainer is TBD. |
| 04. What is its responsibility? | Persist proposals, simulate impact, validate approve/reject/edit, bind revisions to hashes, expire proposals and queue approved resume. |
| 05. What is explicitly outside its responsibility? | Model output cannot authorize execution; no arbitrary mutation or direct publication is available to agents. |
| 06. What are its inputs? | Proposal ID/revision/hash, decision, reason and optional typed operations; fields in [api/schemas.py](backend/veriforge/api/schemas.py). |
| 07. What are its outputs? | Approval status, audit/run events and durable resume job/intent; API returns approval ID/status. |
| 08. What systems depend on it? | Worker resume, independent verification, publication and approval inbox UI. |
| 09. What does it depend on? | Operational SQLite, typed policy checks, LangGraph SQLite checkpoint and worker queue. |
| 10. What data does it own? | `proposals`, `approvals`, `resume_intents`, plus run/job and audit/event references; full column matrix remains TBD — persistence owner. |
| 11. What interfaces does it expose? | `GET /api/v1/approvals`, `POST /api/v1/approvals/{approval_id}/decision`; full status/error field inventory is TBD — API owner. |
| 12. How does it behave at runtime? | Uses `BEGIN IMMEDIATE`; rejects stale revision/hash/binding, expired or already-decided proposal; edit creates a new pending revision; approve queues resume; reject terminates run. |
| 13. How is it configured? | Proposal expiration is 24 h in worker; session/DB/provider settings in [config.py](backend/veriforge/config.py). No configurable approval policy file exists. |
| 14. How is it secured? | Authenticated CSRF-checked session, idempotency, strict typed operations, row/rule/ordinal matching, one disposition per row and stale candidate/base binding. No scan is claimed. |
| 15. What permissions does it require? | Operator decision through local API; worker needs DB/checkpoint/catalog access. Role separation beyond one local operator is not implemented. |
| 16. How is sensitive data handled? | Proposal stores hashes, typed operations and simulation; raw content is not in the interrupt payload. Full report/UI redaction review is TBD — security owner. |
| 17. How does it handle concurrency? | `BEGIN IMMEDIATE`, unique proposal approval constraint, state/hash checks and idempotency; competing decisions were tested and only one durable decision succeeds. Multi-user roles are not implemented. |
| 18. How does it handle duplicate operations? | Idempotency key binds decision request; unique approval per proposal and resume intent per approval; repeated decisions are rejected or replayed. |
| 19. What happens when dependencies fail? | Resume/checkpoint mismatch freezes recovery; stale/expired decisions return conflict; broad failure matrix is TBD — governance owner. |
| 20. What happens when it crashes? | Durable resume intent plus SQLite graph checkpoint resumes in a new worker process; publication-stage uncertainty is separately frozen/reconciled. |
| 21. What are its timeout policies? | Proposal expires after 24 h; no approval request/worker-resume deadline beyond that is configured. |
| 22. What are its retry policies? | Decision replay uses idempotency; no blind side-effect retry. Failed resume becomes recovery-required or failed according to stage. |
| 23. How is it monitored? | Approval, proposal, resume, run and audit event records; no alert or metrics exporter. |
| 24. What metrics prove it is healthy? | Persisted decision status, revision, expiry, resume state and run state; latency metrics are absent. |
| 25. What alerts exist? | None wired; pending and recovery-required states surface in API/UI. |
| 26. What are its performance targets? | No measured approval API/resume latency target — governance owner. |
| 27. What is its maximum tested capacity? | Tests cover small synthetic proposals only; proposal-size/concurrency capacity is unmeasured. |
| 28. How does it scale? | Single-host SQLite/local operator model; multi-user or distributed governance is not implemented. |
| 29. How is it tested? | [governance tests](tests/test_governance_api.py) cover approve/reject/edit, stale hash, expiration, row dispositions and new-process resume; [browser evidence](docs/evidence/integration.md). |
| 30. How is it deployed? | Local API/worker/UI via [start-dev.ps1](scripts/start-dev.ps1); local runbook. |
| 31. How is it rolled back? | Decisions are append-only records; no decision reversal/rollback workflow is implemented. |
| 32. How is its data recovered? | Tested backup/restore preserves the pending approval, operational history and LangGraph checkpoint together; restoration remains at the original data-root path. |
| 33. What operational runbook covers it? | [local-development.md](docs/runbooks/local-development.md) covers normal review; no approval incident/restore playbook exists. |
| 34. What known limitations exist? | Single local operator; current decision executor only accepts `quarantine_by_rule`; no browser test for interrupted service recovery. |
| 35. What technical debt exists? | Field-level API/table audit, multi-user policy, interrupted-service browser test and joint DB/checkpoint restore procedure. |
| 36. What architectural decisions created it? | [ADR-003](docs/adr/ADR-003-langgraph-sqlite-checkpoint.md), [ADR-005](docs/adr/ADR-005-typed-repair-operations.md), [ADR-012](docs/adr/ADR-012-context-constrained-agent-output.md), [ADR-013](docs/adr/ADR-013-one-approval-disposition-per-row.md). |
| 37. What open questions remain? | Multi-user roles, full decision error matrix, checkpoint version migration and recovery objectives remain TBD — governance/operations owners. |

## EXEC — independent verification

| Question | As-built answer / evidence |
|---|---|
| 01. What is it? | Deterministic pre-publication verifier in [quality/verification.py](backend/veriforge/quality/verification.py). |
| 02. Why does it exist? | Independently reconcile source-row dispositions and candidate counts/hash before Lakehouse publication. |
| 03. Who owns it? | Data/integration owner; named individual maintainer is TBD. |
| 04. What is its responsibility? | Reparse immutable source, validate ordinal coverage/duplicate links, count typed candidate rows in DuckDB and recompute canonical hash. |
| 05. What is explicitly outside its responsibility? | No model execution or approval; it verifies but does not authorize publication. |
| 06. What are its inputs? | Raw bytes/format, `ExecutionReport`, Arrow candidate and schema fingerprint. |
| 07. What are its outputs? | Verified counts, candidate hash, numeric aggregate report and method version. |
| 08. What systems depend on it? | Worker governance/resume and Lakehouse publisher path. |
| 09. What does it depend on? | DuckDB, PyArrow, parser, execution report and Iceberg canonical hash helper. |
| 10. What data does it own? | Ephemeral verification result is recorded with run report; it does not own a separate DB table. |
| 11. What interfaces does it expose? | `verify_candidate(raw, source_format, report, candidate, schema_fingerprint)`. |
| 12. How does it behave at runtime? | Requires exactly one disposition per source ordinal, valid earlier nonduplicate references, no pending review, count reconciliation and matching logical hash. |
| 13. How is it configured? | No independent configuration; schema/hash/inputs supplied by deterministic pipeline and publisher. |
| 14. How is it secured? | SQL column identifiers are quoted/escaped; no arbitrary model SQL or user query; no security scan is claimed. |
| 15. What permissions does it require? | In-memory DuckDB and source/candidate data already held by worker; no external write permission. |
| 16. How is sensitive data handled? | Verification is local and does not call a provider; report output contains aggregates. Full aggregate disclosure review is TBD — data/security owner. |
| 17. How does it handle concurrency? | Stateless per-call verifier; concurrent memory/CPU load has not been measured. |
| 18. How does it handle duplicate operations? | It rejects invalid duplicate ancestry and recomputes candidate hash; it does not schedule or publish retries. |
| 19. What happens when dependencies fail? | Raises coded `QualityError` for disposition/reconciliation failure; exhaustive DuckDB error handling is TBD — data owner. |
| 20. What happens when it crashes? | Current run fails before publication; worker restart can reprocess from durable input, but no verifier-level checkpoint exists. |
| 21. What are its timeout policies? | No verifier wall-clock deadline — data owner. |
| 22. What are its retry policies? | No internal retry; worker job failure policy applies. |
| 23. How is it monitored? | Verification method/result and counts are included in run evidence; no metrics exporter. |
| 24. What metrics prove it is healthy? | Count invariants, numeric aggregates and canonical hash comparisons; no live verification latency metric. |
| 25. What alerts exist? | None; failed verification blocks publication and marks run failure/recovery state. |
| 26. What are its performance targets? | No measured target for candidate size or verification time — data owner. |
| 27. What is its maximum tested capacity? | Small synthetic candidate fixtures; numeric overflow and larger candidate limits are not validated. |
| 28. How does it scale? | Local in-memory DuckDB per worker slot; no distributed verifier. |
| 29. How is it tested? | [quality tests](tests/test_quality_pipeline.py) include valid and corrupted candidate reconciliation; integrated evidence reports actual v1/v2 results. |
| 30. How is it deployed? | Called in local worker before publication; no separate service. |
| 31. How is it rolled back? | No persistent mutation to reverse; failed run may be resubmitted after diagnosis. |
| 32. How is its data recovered? | Recompute from immutable source/report/candidate; the consistent backup/restore test validates operational/checkpoint/lakehouse state at the recorded root. Artifact-scale recovery is not measured. |
| 33. What operational runbook covers it? | [local-development.md](docs/runbooks/local-development.md) covers run diagnosis; no verifier-specific runbook. |
| 34. What known limitations exist? | Numeric overflow is reported as a field status; large candidates and all numeric types are not acceptance-tested. |
| 35. What technical debt exists? | Larger candidate coverage, overflow policy, verifier timeout and exhaustive failure mapping. |
| 36. What architectural decisions created it? | [ADR-001](docs/adr/ADR-001-modular-monolith.md), [ADR-005](docs/adr/ADR-005-typed-repair-operations.md), [ADR-013](docs/adr/ADR-013-one-approval-disposition-per-row.md). |
| 37. What open questions remain? | Numeric overflow disposition and tested scale are TBD — data owner; backup of derived evidence is TBD — operations. |

## LAKE — actual Iceberg publication and historical scans

| Question | As-built answer / evidence |
|---|---|
| 01. What is it? | Real PyIceberg publisher/catalog in [lakehouse/](backend/veriforge/lakehouse/). |
| 02. Why does it exist? | Persist verified dataset versions with real snapshots and reconcile ambiguous writes. |
| 03. Who owns it? | Integration owner owns interface and database wiring; named individual maintainer is TBD. |
| 04. What is its responsibility? | Map contract schema, persist intent, overwrite a real Iceberg table, reload catalog, verify snapshot sequence/hash/count and expose history. |
| 05. What is explicitly outside its responsibility? | It does not authorize approvals or create operational migrations; retention/expiration and restore are absent. |
| 06. What are its inputs? | Dataset/run UUIDs, contract, nonempty Arrow candidate, optional hash, layer and approval-bound base snapshot ID. |
| 07. What are its outputs? | `PublicationResult`: table, real snapshot IDs/sequence, row count, candidate hash and reconciliation flags. |
| 08. What systems depend on it? | Worker calls publisher; API exposes snapshot/history/compare/export; UI reads actual results. |
| 09. What does it depend on? | PyIceberg 0.12.0, PyArrow 26.0.1, local SQLite SQL catalog, warehouse and injected publication intent repository. |
| 10. What data does it own? | Iceberg catalog/metadata/data files; operational intent fields are in `Publication` model and migration 0004. |
| 11. What interfaces does it expose? | `publish`, `reconcile`, `scan_snapshot`, `snapshot_history`, `current_snapshot_id`; schemas/hash helpers in publisher module. |
| 12. How does it behave at runtime? | Rejects empty candidates, prechecks approval-bound base, persists intent/write marker, overwrite/reload and requires contiguous tagged sequence, current pointer, count and hash. |
| 13. How is it configured? | Local catalog DB/warehouse/namespace from app settings; table layer permits Silver/Gold. Integrated worker currently writes Silver only. |
| 14. How is it secured? | Generated UUID names, exact schema, empty rejection, stale-base guard and ambiguous-state freeze; no security scan is claimed. |
| 15. What permissions does it require? | Local process read/write on catalog SQLite and warehouse plus operational DB repository; host ACL review is TBD — operations owner. |
| 16. How is sensitive data handled? | Synthetic Iceberg evidence; service does not log row values. Data-file encryption and complete raw/log review are TBD — security owner. |
| 17. How does it handle concurrency? | Publisher instance lock plus worker lock; no external or multi-host writers are supported or tested. |
| 18. How does it handle duplicate operations? | Stable operation ID and candidate hash bind intent; committed replay scans prior operation and avoids another write. |
| 19. What happens when dependencies fail? | Fresh catalog reconciliation accepts only verified tagged sequence; absent/invalid/ambiguous state freezes as `RECOVERY_REQUIRED`. |
| 20. What happens when it crashes? | Write-start marker distinguishes ambiguous write; startup reconciliation can recover tagged sequence; unknown state freezes. |
| 21. What are its timeout policies? | No service-level publication deadline — Lakehouse owner. |
| 22. What are its retry policies? | No blind write retry; replay verifies. Stale approval raises `StaleBaseSnapshotError` before intent/catalog mutation. |
| 23. How is it monitored? | Publication state/recovery reason, run events and actual snapshot IDs; no metrics exporter. |
| 24. What metrics prove it is healthy? | Snapshot scan row count/hash and verified ancestry; no live latency/capacity metrics. |
| 25. What alerts exist? | None wired; recovery-required publication needs operator inspection. |
| 26. What are its performance targets? | Global V3 limits are unmeasured for this service — Lakehouse owner. |
| 27. What is its maximum tested capacity? | Small synthetic datasets; no benchmark or maximum row test. |
| 28. How does it scale? | Local SQLite SQL catalog and one worker process; physical Gold transformation and distributed writers are out of scope. |
| 29. How is it tested? | [publisher tests](tests/test_iceberg_publication.py), governance real-history tests and `docs/evidence/integration.md` actual v1/v2 snapshots. |
| 30. How is it deployed? | Local worker startup; no separate lakehouse service. |
| 31. How is it rolled back? | No snapshot expiration or rollback API; historical scans exist. Backup restore is validated at the recorded root, but a direct snapshot rollback action is not implemented. |
| 32. How is its data recovered? | Operation-tagged snapshots reconcile, including subprocess death after the real Iceberg commit; backup restores catalog, warehouse and historical scans at the recorded root. External-writer recovery is untested. |
| 33. What operational runbook covers it? | [local-development.md](docs/runbooks/local-development.md) covers ambiguity guidance; no restore runbook exists. |
| 34. What known limitations exist? | Local SQL catalog and one writer; sales-shaped Gold only; no external-writer reconciliation or snapshot expiry; restore requires original root; sustained capacity is unmeasured. |
| 35. What technical debt exists? | Field-level table schema/version policy, Gold behavior, restore and external writer evidence. |
| 36. What architectural decisions created it? | [ADR-004](docs/adr/ADR-004-real-pyiceberg.md), [ADR-008](docs/adr/ADR-008-overwrite-reconciliation.md), [ADR-011](docs/adr/ADR-011-iceberg-write-start-marker.md). |
| 37. What open questions remain? | Additional Gold contract shapes, snapshot retention, relocated restore and capacity targets remain TBD — Lakehouse/operations owners. |

## UI — operator control center

| Question | As-built answer / evidence |
|---|---|
| 01. What is it? | Next.js TypeScript application in [frontend/app/](frontend/app/) and [components/](frontend/components/). |
| 02. Why does it exist? | Let a local operator inspect actual pipeline state and make governed decisions. |
| 03. Who owns it? | Frontend/integration owner; named individual maintainer is TBD. |
| 04. What is its responsibility? | Render overview, datasets, runs, quality, approvals, agents, lakehouse, audit and settings; submit API commands. |
| 05. What is explicitly outside its responsibility? | It does not authoritatively compute metrics or access DB/catalog directly. |
| 06. What are its inputs? | Typed API responses and operator form input through [frontend/lib/api.ts](frontend/lib/api.ts); full page-to-field map is TBD — frontend owner. |
| 07. What are its outputs? | Dataset/upload/run/schedule/approval commands and views backed by API; per-control mutation matrix is TBD. |
| 08. What systems depend on it? | Local FastAPI API and authenticated operator session. |
| 09. What does it depend on? | Next.js, React, TypeScript, Tailwind and npm lock; dependencies in [package.json](frontend/package.json). |
| 10. What data does it own? | Ephemeral browser view/form state only; operational state is API/SQLite-owned. |
| 11. What interfaces does it expose? | Pages: `/`, `/datasets`, `/datasets/[id]`, `/runs`, `/runs/[id]`, `/approvals`, `/quality`, `/agents`, `/lakehouse`, `/audit`, `/settings`, `/login`. |
| 12. How does it behave at runtime? | Fetches real API values, has loading/error/empty states, polls approvals, and sends CSRF/idempotency headers for mutations. |
| 13. How is it configured? | API base through same-origin Next proxy; local URLs and startup in [runbook](docs/runbooks/local-development.md). |
| 14. How is it secured? | Same-origin credentials, API session gates, mutation CSRF token and no direct DB access; accessibility and security review are incomplete. |
| 15. What permissions does it require? | Browser access to local web/API; operator session for mutation. No filesystem or database permission. |
| 16. How is sensitive data handled? | UI receives reports and proposal metadata from API; per-field minimization/retention and browser storage review is TBD — frontend/security owner. |
| 17. How does it handle concurrency? | Refreshes live records and handles 409 stale approval by reloading; multi-tab/user races beyond API validation are not tested. |
| 18. How does it handle duplicate operations? | API client generates mutation idempotency keys; UI refreshes authoritative result after decision. |
| 19. What happens when dependencies fail? | API client presents unavailable/error states; full route-by-route error UX coverage is TBD — frontend owner. |
| 20. What happens when it crashes? | Browser reloads persisted API state; unsaved drafts are ephemeral and recovery is not promised. |
| 21. What are its timeout policies? | No explicit fetch deadline; browser/network timeout behavior is TBD — frontend owner. |
| 22. What are its retry policies? | Manual refresh/reload; no general automatic request retries. |
| 23. How is it monitored? | UI reflects readiness, runs and audit/events; no frontend telemetry is configured. |
| 24. What metrics prove it is healthy? | Frontend lint/typecheck/build, standard browser workflow and axe checks pass for tested states; no user experience or runtime telemetry measure exists. |
| 25. What alerts exist? | No UI alerting; errors are displayed in page state. |
| 26. What are its performance targets? | No measured page-load or interaction budget — frontend owner. |
| 27. What is its maximum tested capacity? | Playwright exercised one synthetic workflow; large lists/responsive breakpoints are not measured. |
| 28. How does it scale? | Local browser client; no SSR multi-user deployment claim. |
| 29. How is it tested? | `npm run lint`, `npm run typecheck`, `npm run build`, standard and provider-outage Playwright flows in `docs/evidence/integration.md`. |
| 30. How is it deployed? | Local Next.js process via `scripts/start-dev.ps1`, default URL `http://127.0.0.1:3000`. |
| 31. How is it rolled back? | No release deployment/rollback procedure is exercised. |
| 32. How is its data recovered? | UI view state is fetched again; durable operator state is in API DB. Unsaved browser draft recovery is not implemented. |
| 33. What operational runbook covers it? | [local-development.md](docs/runbooks/local-development.md). |
| 34. What known limitations exist? | Standard and provider-outage workflows plus axe states are tested; complete route/error coverage and broader viewport coverage remain open. |
| 35. What technical debt exists? | Endpoint field map, fetch timeout, full accessibility conformance, larger viewports and additional failure-state browser coverage. |
| 36. What architectural decisions created it? | [ADR-006](docs/adr/ADR-006-nextjs-ui.md), [ADR-001](docs/adr/ADR-001-modular-monolith.md). |
| 37. What open questions remain? | axe checks cover sign-in and nine workspace states plus mobile-menu focus, but full accessibility conformance, large-list behavior, field minimization and page latency are unverified. |

## OBS — redacted lifecycle observability

| Question | As-built answer / evidence |
|---|---|
| 01. What is it? | Durable run/audit events, reports, agent provenance and worker heartbeat in persistence/API/worker modules. |
| 02. Why does it exist? | Let an operator inspect lifecycle, failure and publication evidence without trusting dashboard placeholders. |
| 03. Who owns it? | Observability/integration owner; named individual maintainer is TBD. |
| 04. What is its responsibility? | Record run transitions, operator/worker actions, agent outcomes and worker availability. |
| 05. What is explicitly outside its responsibility? | No metrics exporter, alert delivery or centralized logging service is implemented. |
| 06. What are its inputs? | Worker/API events, audit actions, report data and periodic heartbeat state. |
| 07. What are its outputs? | `run_events`, `audit_events`, run report and `var/runtime/worker-heartbeat.json`; API exposes reads. |
| 08. What systems depend on it? | Readiness, run detail/report, audit UI and local operator diagnosis. |
| 09. What does it depend on? | Operational SQLite and local filesystem; model provenance is supplied by agent runtime. |
| 10. What data does it own? | Event sequence/type/payload/time, audit actor/action/resource/correlation/result/payload/time and heartbeat status. Exact payload schema inventory remains TBD — observability owner. |
| 11. What interfaces does it expose? | `GET /api/v1/runs/{id}/events`, `/report`, `/api/v1/audit`, `/health/ready`; response models in API schemas. |
| 12. How does it behave at runtime? | Appends lifecycle/audit records; worker rewrites heartbeat about every 10 s; readiness considers heartbeat stale after 30 s. |
| 13. How is it configured? | Data root and heartbeat paths derive from `VERIFORGE_DATA_DIR`; no log retention/metric exporter configuration. |
| 14. How is it secured? | API reads require operator session; provider exceptions are reduced to safe codes/types. Full payload-by-payload redaction review is TBD — security owner. |
| 15. What permissions does it require? | API/worker access to operational DB and runtime file; no separate service identity or ACL profile is documented. |
| 16. How is sensitive data handled? | Agent context is bounded/redacted and many event payloads store IDs/counts; comprehensive audit/report/log content review is incomplete. |
| 17. How does it handle concurrency? | Event sequence unique per run; DB writes transactional. Heartbeat is one local worker file under process lock. |
| 18. How does it handle duplicate operations? | Run idempotency and unique run/event sequence constraints; audit event duplicate policy/retention is not defined. |
| 19. What happens when dependencies fail? | Readiness reports DB or worker unavailable; failed jobs/events persist where DB remains available. Logging/DB outage behavior is not fully tested. |
| 20. What happens when it crashes? | Heartbeat becomes stale; worker restart requeues/reconciles according to stage. Event/audit DB recovery is unvalidated. |
| 21. What are its timeout policies? | Readiness heartbeat freshness threshold is 30 s; log/report/API read deadlines are not configured. |
| 22. What are its retry policies? | Worker refreshes heartbeat periodically; event writes follow transaction outcomes, no separate export retry. |
| 23. How is it monitored? | Readiness, heartbeat, event/report API and local logs. |
| 24. What metrics prove it is healthy? | Heartbeat timestamp/status, persisted run transitions and agent provenance; aggregate latency/error-rate metrics are absent. |
| 25. What alerts exist? | No alert rules or notification channel are implemented. |
| 26. What are its performance targets? | No event-volume, retention or query-latency target is measured — observability owner. |
| 27. What is its maximum tested capacity? | Small synthetic event histories; long-running volume/retention is unmeasured. |
| 28. How does it scale? | Local SQLite and one worker; no centralized collector or multi-host aggregation. |
| 29. How is it tested? | API/admission, worker and governance tests; integrated evidence confirms run/report/audit views. |
| 30. How is it deployed? | Part of local API/worker processes; local logs and runtime files under ignored `var/`. |
| 31. How is it rolled back? | No retention/deletion or schema rollback procedure has been validated. |
| 32. How is its data recovered? | Audit and run events in operational SQLite are included in tested backup/restore; worker heartbeat is regenerated on startup. |
| 33. What operational runbook covers it? | [local-development.md](docs/runbooks/local-development.md) includes heartbeat and diagnosis; no observability incident runbook. |
| 34. What known limitations exist? | No metrics backend, alerts, event retention, full redaction verification, or long-running volume test. |
| 35. What technical debt exists? | Payload-by-payload event catalogue, retention, alert thresholds, metrics and backup tests. |
| 36. What architectural decisions created it? | [ADR-001](docs/adr/ADR-001-modular-monolith.md), [ADR-002](docs/adr/ADR-002-sqlite-state-ownership.md), [ADR-009](docs/adr/ADR-009-local-only-provider-boundary.md). |
| 37. What open questions remain? | Event retention, alert ownership, redaction inventory and observability SLOs are TBD — observability/security/operations owners. |

## As-built review status and remaining field-level gaps

The source-backed descriptions above replace the generic target-design answers. This does **not** close the 37-question engineering-record gate. Before marking it complete, owners still need to add:

- A route-by-route API request, response, error, auth and idempotency matrix.
- A table-by-table column/constraint/index/retention map for operational SQLite and publication intent wiring.
- Enumerated run/audit event types and payload schemas, plus redaction/retention decisions.
- Tested OS identity/ACL posture, security boundary cases, sustained capacity, retry/deadline policies and full route/table/event records. The 25 MiB upload boundary, parser row/column limits, bounded queue, synthetic backup/restore and worker crash recovery are now evidenced separately; these do not close the remaining security, scale or inventory gaps.
- Per-route browser error/accessibility/responsive coverage and complete provider-output quality thresholds. axe checks and provider-outage behavior are tested for the documented states, not full conformance.
- Sustained worker lease-expiry behavior and retry/deadline policies. Subprocess crash recovery during the catalog-commit/SQLite-ledger window is now tested.

Owners: API and persistence details — integration owner; data limits — data owner; event/alert/retention — observability owner; OS ACL/security verification — security owner; browser evidence — frontend owner. See [AUDIT_TRACEABILITY.md](AUDIT_TRACEABILITY.md) for requirement states. ADR-005's original Pydantic-spike paragraph is retained as historical context and its current implementation evidence is added below that decision record.
