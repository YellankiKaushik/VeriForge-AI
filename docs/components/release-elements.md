# Release element records

The records below extend the component records in `ELEMENT_RECORDS.md`. The API field reference is [OpenAPI](../interfaces/openapi.json) and the physical table definitions are [SQLite DDL](../database-schema.sql). The added records document physical Gold, cancellation, backup/restore, publication recovery, runtime/provider execution and operational persistence using the 37-question structure. Individual route/table/event records and security validation remain open.

| Question | Gold publication | Queued cancellation | Backup and restore |
|---|---|---|---|
| 01 Identity | `lakehouse/gold.py` | `POST /runs/{id}/cancel` | `persistence/backup.py` |
| 02 Purpose | Sales totals with lineage | Stop unclaimed work | Recover a consistent local state |
| 03 Owner | Integration owner | API owner | Operations owner |
| 04 Responsibility | Derive and publish verified totals | Atomically cancel queued jobs | Copy, hash and restore state |
| 05 Boundary | Sales contract only | Cannot cancel active writes | Original root path required |
| 06 Inputs | Silver snapshot and contract | Run ID and request key | Data root, backup or target path |
| 07 Outputs | Gold snapshot and intent | Terminal run response | Manifest and verification report |
| 08 Dependents | Worker, explorer | Run detail and scheduler | Local operator |
| 09 Dependencies | PyIceberg, DuckDB, SQLite | FastAPI, SQLite | SQLite, PyIceberg, filesystem |
| 10 Owned data | `gold_publications`, Gold table | Run, job and event rows | Backup files and manifest |
| 11 Interface | `publish_sales_gold` | OpenAPI cancel route | `veriforge.cli backup/restore` |
| 12 Runtime | Runs after Silver verification | Requires queued or retry state | Requires stopped writers |
| 13 Configuration | Sales field names and decimal scale | Existing local API settings | Data root and API port |
| 14 Controls | Verify source hash and aggregate | Transaction serializes with claim | Hash and integrity verification |
| 15 Permissions | Worker local filesystem access | Existing operator session | Local access to state and backup |
| 16 Data handling | Stores totals and lineage | Stores reason code and events | Excludes bootstrap credential |
| 17 Concurrency | Worker publisher mutex | SQLite immediate transaction | Worker lock while copying |
| 18 Idempotency | Stable operation ID | Replayed decision returns same result | Existing targets rejected |
| 19 Dependency failure | Run remains in recovery | Transaction rolls back | Command reports failure |
| 20 Crash | Reconcile tagged snapshots | Transaction commits or rolls back | Staging precedes final rename |
| 21 Timeout | Local catalog behavior | SQLite busy timeout | SQLite backup and integrity checks |
| 22 Retry | Reconcile or hold ambiguity | Retry with same key | Use a new destination after failure |
| 23 Monitoring | Run status and publication ledger | Run event and audit event | Command result and manifest |
| 24 Health evidence | Gold snapshot scan | Job cannot be claimed after cancellation | Restored snapshot scans |
| 25 Alerts | No external alerts | No external alerts | No external alerts |
| 26 Performance target | Unmeasured | Unmeasured | Unmeasured |
| 27 Tested capacity | Two sales versions | Two claim states | Synthetic state only |
| 28 Scaling | One local publisher | Single SQLite writer at a time | Local filesystem |
| 29 Tests | `test_gold_publication.py` | `test_worker_crash_recovery.py` | `test_backup_restore.py` |
| 30 Deployment | Worker with migration 0005 | Local API and UI | Windows-compatible CLI |
| 31 Rollback | Restore consistent state | Submit a new run if needed | Preserve original directory separately |
| 32 Recovery | Verify source and Gold intent | Committed terminal event persists | Restore at recorded absolute path |
| 33 Runbook | [Publication evidence](../evidence/publication-release.md) | [Local development](../runbooks/local-development.md) | [Backup runbook](../runbooks/backup-restore.md) |
| 34 Limitations | Sales aggregation only | Active work drains | Relocation unsupported |
| 35 Debt | Additional contracts | Active cooperative cancellation | Cross-path migration |
| 36 Decisions | [ADR 011](../adr/ADR-011-physical-gold.md) | V3 local worker boundary | V3 local recovery boundary |
| 37 Open questions | Additional aggregate contracts | Active cancellation semantics | Relocated warehouse migration |

## Publication intent and crash recovery

| Question | As-built answer / evidence |
|---|---|
| 01 Identity | `backend/veriforge/lakehouse/intents.py`, `publisher.py`, `jobs/worker.py`. |
| 02 Purpose | Reconcile SQLite intent with committed Iceberg snapshots across worker restarts. |
| 03 Owner | Integration and lakehouse owner. |
| 04 Responsibility | Persist stable operation ID, candidate hash and expected table state before write; record and reconcile snapshot evidence. |
| 05 Boundary | One local SQL catalog/warehouse; external concurrent catalog writers are not supported. |
| 06 Inputs | Dataset/layer, non-empty verified candidate, stable run/operation identity and expected base snapshot. |
| 07 Outputs | Publication state, operation properties, committed snapshot ID and reconciliation events. |
| 08 Dependents | Worker, run state, lakehouse APIs, Silver and sales Gold tables. |
| 09 Dependencies | PyIceberg 0.12.0, SQLAlchemy/SQLite, local catalog database and warehouse filesystem. |
| 10 Owned data | Silver `publications` and separate `gold_publications` ledgers plus operation properties on Iceberg snapshots. |
| 11 Interface | `IcebergPublisher.publish`, `reconcile`, publication repositories, and worker recovery. |
| 12 Runtime | Save intent, admit the catalog write, write/refresh table, inspect snapshots, then persist the result. Recovery compares intent properties and snapshot ancestry before choosing a state. |
| 13 Configuration | Local catalog database, warehouse and data root from application settings. |
| 14 Controls | Reject empty candidates; persist candidate hash/base state; keep stable operation ID; mark unverifiable write state `RECOVERY_REQUIRED`. These controls have functional evidence; security assessment remains NOT_TESTED. |
| 15 Permissions | Local worker OS identity reads/writes application DB, catalog and warehouse; host ACL profile is unverified. |
| 16 Sensitive data | Candidate values are written to local Iceberg data files; logs and ledgers record hashes/IDs/counts, not intended as row exports. Full disclosure review is unverified. |
| 17 Concurrency | Single worker process lock and publisher serialization; no multi-host writer support. |
| 18 Idempotency | Stable operation ID and candidate hash; tagged snapshots resolve replay without blindly repeating a successful logical publication. |
| 19 Dependency failure | Missing or ambiguous snapshot evidence freezes the operation in `RECOVERY_REQUIRED`. |
| 20 Crash | Subprocess tests cover pre-write death, post-catalog-commit/pre-SQLite-result death, Silver/Gold interruption and repeated recovery. |
| 21 Timeout | Local filesystem/catalog operation has no separate publication deadline. |
| 22 Retry | Restart reconciliation reuses the persisted intent; ambiguous post-write states block retry. |
| 23 Monitoring | Publication ledger, run/job states, structured run events and audit events. |
| 24 Health evidence | Reloaded table scan, candidate hash, snapshot properties and historical row checks. |
| 25 Alerts | No external alerting; operator inspects `RECOVERY_REQUIRED` and audit history. |
| 26 Performance target | No publication latency or throughput target measured. |
| 27 Tested capacity | Synthetic v1/v2 sales fixtures and crash injection; sustained or large-table capacity is unmeasured. |
| 28 Scaling | Single-host local SQL catalog and worker. |
| 29 Tests | `tests/test_iceberg_publication.py`, `tests/test_worker_crash_recovery.py`, `tests/test_gold_publication.py`. |
| 30 Deployment | Started by the local worker command or `scripts/start-dev.ps1`; migration `0005_gold_publications` adds Gold ledger. |
| 31 Rollback | No direct snapshot rollback or expiration endpoint. Recovery preserves history; restoring a backup uses the runbook. |
| 32 Recovery | Restart reconciliation plus consistent backup/restore at the recorded data-root path. |
| 33 Runbook | [Publication evidence](../evidence/publication-release.md), [backup runbook](../runbooks/backup-restore.md). |
| 34 Limitations | Local single-writer assumption, absolute path restore constraint, sales-shaped Gold only, no snapshot expiration. |
| 35 Debt | External-writer reconciliation, retention/expiration and sustained table-size tests. |
| 36 Decisions | [ADR-002](../adr/ADR-002-sqlite-state-ownership.md), [ADR-011](../adr/ADR-011-physical-gold.md). |
| 37 Open questions | External writer policy, snapshot retention, relocated restore and publication capacity targets. |

## Runtime agents and model providers

| Question | As-built answer / evidence |
|---|---|
| 01 Identity | `backend/veriforge/agents/` and `backend/veriforge/orchestration/`. |
| 02 Purpose | Produce typed investigation, remediation and reporting outputs while leaving authorization to deterministic policy and the operator. |
| 03 Owner | AI/integration owner. |
| 04 Responsibility | Run investigator, remediator and reporter through a typed LangGraph workflow and persist execution provenance. |
| 05 Boundary | No model-issued SQL, shell, arbitrary filesystem operation, approval or publication permission. |
| 06 Inputs | Bounded typed `AgentContext` with quality findings, aggregates, contract field names and known rule references. |
| 07 Outputs | Typed diagnosis, allowlisted proposal, report and provider/model/mode/outcome records. |
| 08 Dependents | Worker, proposal policy, approval service and run report UI. |
| 09 Dependencies | LangGraph, Pydantic, SQLite checkpointing, rules provider and optional local provider adapters. |
| 10 Owned data | Per-role execution record and checkpoint state; authoritative run result remains in SQLite/report records. |
| 11 Interface | Agent runtime/provider protocol, typed schemas and graph entry point. |
| 12 Runtime | Deterministic supervisor routes based on profiler findings; output schema and rule references are validated before proposal use. |
| 13 Configuration | Provider defaults to `rules`; optional Ollama or local API URL/model/timeout from settings. |
| 14 Controls | Typed allowlists and deterministic policy gate execution. Security review and adversarial prompt-injection tests remain NOT_TESTED. |
| 15 Permissions | In-process typed data and configured provider connection; no direct side-effect tools. |
| 16 Sensitive data | Agent context is bounded and excludes raw row payloads; full field/log review remains open. |
| 17 Concurrency | Workflow invocation is tied to a durable run and worker slot; multi-host invocation is unsupported. |
| 18 Idempotency | Persisted graph checkpoint and stable run identity; external side effects occur after deterministic verification and approval. |
| 19 Dependency failure | Timeout, unavailable provider and invalid structured output are recorded; rules fallback is labeled. |
| 20 Crash | SQLite checkpoints support process restart and pending approval resume; recovery tests cover approval flow. |
| 21 Timeout | Provider timeout is configurable within 1–60 seconds. |
| 22 Retry | Bounded graph retries; provider errors are recorded and do not become model success. |
| 23 Monitoring | Agent execution records and run report status/duration. |
| 24 Health evidence | Structured output validation and persisted provider/model/outcome. |
| 25 Alerts | No external alert delivery; local UI and run status expose failures. |
| 26 Performance target | No agent latency or throughput SLA; call durations in runtime evidence are single-run observations. |
| 27 Tested capacity | Actual local Ollama calls verified for all three roles on synthetic v1; maximum context and concurrency unmeasured. |
| 28 Scaling | One local process/worker configuration; no distributed inference coordinator. |
| 29 Tests | `tests/test_agent_runtime.py`, `tests/test_governance_api.py`; [runtime evidence](../evidence/runtime-release.md). |
| 30 Deployment | Local Python backend; Ollama is optional and not required for rules-mode CI. |
| 31 Rollback | Select the rules provider or stop the worker; model migration and rollback policy remains unmeasured. |
| 32 Recovery | LangGraph checkpoint SQLite is included in consistent backup and restore; incompatible checkpoint schema migration remains a manual recovery concern. |
| 33 Runbook | [Runtime evidence](../evidence/runtime-release.md), [README provider setup](../../README.md). |
| 34 Limitations | Rules fallback is not model inference; local model output can fail validation; no paid/cloud inference was used. |
| 35 Debt | More provider model/structured-output compatibility cases and version pinning policy. |
| 36 Decisions | [ADR-003](../adr/ADR-003-langgraph-sqlite-checkpoint.md), [ADR-005](../adr/ADR-005-typed-repair-operations.md), [ADR-009](../adr/ADR-009-local-only-provider-boundary.md). |
| 37 Open questions | Model upgrade policy, output-quality thresholds, and security-reviewed prompt-injection test plan. |

## Operational persistence and audit state

| Question | As-built answer / evidence |
|---|---|
| 01 Identity | Operational SQLite, LangGraph checkpoint SQLite, local Iceberg catalog and append-only audit/event tables. |
| 02 Purpose | Persist jobs, approvals, run history, checkpoint continuation, publication intents, audit trail and snapshot metadata. |
| 03 Owner | Persistence/integration owner. |
| 04 Responsibility | Durable local state, transactional mutation boundaries, migrations, backup and restore. |
| 05 Boundary | SQLite is single-host state; catalog and warehouse files stay local; no distributed database. |
| 06 Inputs | Typed application commands, worker transitions, audit events and Iceberg metadata. |
| 07 Outputs | Current state, ordered events, approval decisions, checkpoints and snapshot history. |
| 08 Dependents | API, worker, UI, agent graph, publisher and operator CLI. |
| 09 Dependencies | SQLite, SQLAlchemy/Alembic, PyIceberg SQL catalog and filesystem. |
| 10 Owned data | Table/column DDL is in [database-schema.sql](../database-schema.sql); checkpoint records use their separate store. |
| 11 Interface | ORM/repositories, migrations and read-only API projections. |
| 12 Runtime | WAL mode and transactional updates; publication and approval changes use explicit state transitions. |
| 13 Configuration | `VERIFORGE_DATA_DIR` selects operational DB, checkpoint, catalog, warehouse and raw paths. |
| 14 Controls | Constraints, unique keys, state/hash checks and local session/CSRF implementation are present in source; security probes were not run. |
| 15 Permissions | Local process file access only; OS ACL/service identity testing is open. |
| 16 Sensitive data | Raw bytes remain in the local data root; operational tables store IDs/hashes and workflow state. Full field-level retention review is open. |
| 17 Concurrency | SQLite transactions serialize critical mutations; one worker lock protects job ownership. |
| 18 Idempotency | Durable request keys, unique publication operation IDs and unique approval/run constraints. |
| 19 Dependency failure | Mutations fail or preserve recovery state; ambiguous publication blocks unsafe replay. |
| 20 Crash | SQLite transactions recover on reopen; worker recovery reconciles state; backup test verifies checkpoint and Iceberg history. |
| 21 Timeout | SQLite busy timeout is configured; there is no application-wide DB maintenance timeout objective. |
| 22 Retry | Idempotent commands can be retried; failed jobs do not have a general automatic retry schedule. |
| 23 Monitoring | Durable run events, audit events, worker heartbeat and CLI backup manifest. |
| 24 Health evidence | SQLite integrity check, restored data hashes and historical/current Iceberg scans. |
| 25 Alerts | No remote alert service; local health endpoint and operator reports only. |
| 26 Performance target | No DB throughput or event retention target measured. |
| 27 Tested capacity | Synthetic fixture and bounded 100-job admission; long-duration DB contention unmeasured. |
| 28 Scaling | Single local host and SQLite writer model. |
| 29 Tests | `tests/test_backup_restore.py`, `tests/test_capacity.py`, `tests/test_worker_crash_recovery.py`. |
| 30 Deployment | Local start/stop scripts and Alembic migrations through `0005_gold_publications`. |
| 31 Rollback | Existing data is not overwritten by restore; migration downgrade/rollback has not been exercised. |
| 32 Recovery | Online SQLite backup, writer quiescence, manifest/hash verification and isolated staging restore at original root. |
| 33 Runbook | [Backup and restore](../runbooks/backup-restore.md); [database notes](../database.md). |
| 34 Limitations | Absolute Iceberg references constrain relocation; no retention/purge policy or multi-host state. |
| 35 Debt | Per-table owner/retention inventory, migration rollback proof, event retention and sustained contention tests. |
| 36 Decisions | [ADR-002](../adr/ADR-002-sqlite-state-ownership.md), [ADR-003](../adr/ADR-003-langgraph-sqlite-checkpoint.md), [ADR-010](../adr/ADR-010-host-runtime-and-locks.md). |
| 37 Open questions | Retention periods, OS access profile, migration rollback and multi-host state are not release targets. |
