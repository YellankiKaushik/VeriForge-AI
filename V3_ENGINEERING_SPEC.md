# VeriForge AI V3 — normative engineering refinements

The original V3 baseline used the LakeGuard name. Historical identifiers and design examples remain for traceability. See [branding exceptions](docs/branding.md).

## Release evidence update

The approved local implementation adds physical sales Gold tables, original-path backup and restoration, and queued-run cancellation. Verification and remaining limitations are recorded in [publication evidence](docs/evidence/publication-release.md), [backup evidence](docs/evidence/backup-restore.md), and the [requirement ledger](AUDIT_TRACEABILITY.md). The V3 precedence rules continue to apply.

Status: approved normative specification, 2026-12-24. This file overrides conflicting V2 wording. As-built results and remaining implementation gaps are recorded in `docs/evidence/integration.md` and `AUDIT_TRACEABILITY.md`. Owner: project maintainer, with the Codex integration owner coordinating implementation.

## 1. Release scope and semantics
P0-core is the challenge fallback: deterministic CSV pipeline, real tests, readable Codex evidence. P0-advanced adds all FR-001–013; FR-005 cannot pass without real model calls. FR-014, physical Gold tables, cloud, arbitrary SQL and OLake integration are P1. Never label core fallback as the full advanced product. Missing required features must be disclosed. Prioritize the vertical slice before parallel work. Freeze features at least four hours before submission deadline; if time is insufficient, submit only the working scope. The campaign does not require Iceberg or LLMs.

## 2. State, ownership and transaction boundaries
Operational DB is authoritative for admission, approvals and run status; graph DB for continuation; catalog for committed data. One worker process holds an OS lock for its entire lifetime; verify lock semantics on the actual OS. API must not launch a worker. Two job slots, one publisher; stale heartbeat warns at 30 seconds, lease 60 seconds. Never steal a lease from a live worker. No lock is held across human wait except logical dataset reservation. A stuck live worker requires operator stop and confirmed exit before recovery. Use UTC wall time for persisted deadlines, monotonic time for in-process timeouts.

| State | Allowed next states | Guard |
|---|---|---|
| QUEUED | RUNNING, FAILED | claim transaction or permanent admission failure |
| RUNNING | WAITING_APPROVAL, VERIFYING, RETRY_WAIT, FAILED, RECOVERY_REQUIRED | checkpoint or verified durable transition |
| WAITING_APPROVAL | QUEUED, REJECTED, RECOVERY_REQUIRED | durable decision, expiry or inconsistent state |
| VERIFYING | PUBLISHING, FAILED, RETRY_WAIT | candidate verified or no write yet |
| PUBLISHING | SUCCEEDED, RECOVERY_REQUIRED | reconciled catalog commit; report persisted |
| RETRY_WAIT | QUEUED, FAILED | due and attempts remaining |
| RECOVERY_REQUIRED | SUCCEEDED, QUEUED, FAILED | operator-approved reconciliation; no blind retry |
| SUCCEEDED, REJECTED, FAILED | none | new run revision for replay |

Each transition is compare-and-set on prior state and run version; append event in same transaction. Add runs.state_version integer >=0. Use conditional updates for lease owner and job state; zero affected rows means stop. Job attempts count claims, not heartbeats; approval resume uses a distinct job kind and does not consume failed retry budget. Job retry only before a known-safe boundary. Persist retry reason and due time. Terminal run and active job finalization occur in one operational transaction. After commit but before report, remain PUBLISHING; regenerate derived report without republishing. If report cannot be regenerated, RECOVERY_REQUIRED with committed snapshot explicitly visible.

## 3. Physical persistence refinements
Use Alembic migrations, not ad hoc SQL on startup. All IDs TEXT UUID except snapshot decimal strings; all UTC times normalized to fixed ISO format. Foreign keys enabled on every connection. Apply WAL and synchronous FULL on operational/checkpoint stores where supported; validate catalog configuration separately. Schema from master §12 plus V2 additions remains baseline.

| Table | Additional invariant / index |
|---|---|
| datasets | normalized name unique; status enum ACTIVE/ARCHIVED; active contract must belong to dataset |
| contracts | UNIQUE(dataset_id,version); version >=1; immutable hash and schema after creation |
| uploads | UNIQUE(dataset_id,sha256); bytes >0 and <=26214400; raw_path unique; no client path |
| runs | UNIQUE(fingerprint); composite FKs (dataset_id,upload_id) and (dataset_id,contract_id) backed by parent UNIQUE pairs; state_version >=0; active dataset partial unique index |
| jobs | UNIQUE(run_id,kind,attempt_group); attempts >=0; running requires owner and lease; index(state,available_at,id) |
| proposals | UNIQUE(run_id,revision); immutable hashes; status PENDING/APPROVED/REJECTED/SUPERSEDED/EXPIRED; one pending per run |
| approvals | UNIQUE(proposal_id); decision APPROVE/REJECT/EDIT/EXPIRE; immutable actor/reason/time/hash |
| resume_intents | UNIQUE(approval_id); state PENDING/CLAIMED/DONE/RECOVERY_REQUIRED; index(state,created_at) |
| publications | UNIQUE(run_id), UNIQUE(operation_id); state INTENT/COMMITTED/RECOVERY_REQUIRED; committed requires snapshot_id; index(table_identifier,state) |
| run_events | UNIQUE(run_id,seq); seq >=1; allocate in same transaction as transition |
| schedules | UNIQUE(dataset_id); interval_seconds >=60; index(enabled,next_due_at) |
| idempotency_keys | composite PK(actor_id,route,key); add response_status and state IN_PROGRESS/COMPLETE; expiry index |
| sessions | hash PK; expiry index; never store plaintext token; add csrf_hash and revoked_at |

Parent deletion RESTRICT; no automatic cascades deleting evidence. JSON columns validated by typed application models and JSON validity check if available. Contract activation transaction rejects active runs and checks expected version. No unsupported schema evolution; contract revision is not permission to change table schema. Store run artifact manifest with relative path, bytes, SHA256, schema version and run ID; atomic temp rename before recording reference. Startup detects orphan files but never deletes them automatically. Idempotency reservation and command admission must share transaction; upload temp bytes can precede reservation but cannot become authoritative without successful admission. In-progress duplicate returns 409 with retry guidance; expired keys do not bypass permanent run fingerprint.

## 4. Approval and graph recovery
Persist proposal and simulation before entering a separate interrupt node. The node has no side effects; JSON payload contains proposal ID/revision/hash only. Use durable thread ID = run ID and pin graph version. Resume payload is acknowledgement identifier, not authority. Read decision from DB and revalidate policy, expiry at decision time, source hash, candidate hash, contract version and expected base snapshot. Expiry blocks new decisions; already valid decisions may resume unless policy/input/base changed. Edits supersede old proposal, create new revision and re-simulate; never execute edited operations without new approval. Reject/expire records terminal decision and closes reservation; reconcile any pending graph without invoking mutation. On crash between proposal persistence and checkpoint, replay idempotent proposal creation using stable run/revision. On crash between decision and enqueue, transactional resume intent guarantees discovery. On crash after graph resumes but before intent DONE, inspect checkpoint and authoritative run status; never submit a second blind resume. If incompatible graph version or uncertain state, stop and require recovery. Use synchronous checkpoint durability if supported by pinned version; verify in Phase 0.

## 5. Iceberg publication protocol
Persist stable operation ID derived from run ID and candidate hash before any table mutation. Single publisher lock covers base read, validation, write and reconciliation. Record expected base, schema fingerprint, candidate hash, row count and table identifier. Initial empty table creation may be retried only after catalog existence/schema/ownership check. Use full overwrite of validated dataset version, not append. Snapshot properties identify operation, run and candidate. On success or exception reload catalog from fresh connection. Inspect matching snapshots and ancestry; accept only a contiguous sequence belonging to the operation, with final snapshot current and actual scan matching canonical candidate hash/count. If no match, unchanged base is necessary but not sufficient for retry: only retry a documented definite pre-commit failure, with no live publisher and verified catalog state. Otherwise freeze dataset. If matching snapshot is not current or unexpected writer exists, freeze; no external writers supported. Do not delete orphan files or expire snapshots in MVP. After ledger commit, graph replay returns recorded result only after validating catalog. Historical queries use real snapshot IDs; reject IDs outside dataset. Hash logical ordered canonical rows (sort by stable source ordinal or canonical row order), not Parquet bytes or scan order. Phase 0 must test empty candidate behavior; until verified, block zero-row publication with explicit error.

## 6. API and UI interaction refinements
Use paths from master §10 and V2 API-018/019. API-016 consists of two endpoints; liveness is process-only, readiness checks migrations/storage/worker. Mutations require origin validation, CSRF except bootstrap login (strict origin plus bootstrap secret), and idempotency on command endpoints. Session response 204 carries cookie and CSRF token in response header; frontend stores CSRF in memory and obtains new session after reload if needed. Never put bootstrap secret in URL or bundle. Rate limit per session plus login per loopback client; 60 reads/min, 10 mutations/min; active polling every 2s uses one run endpoint and incremental event fetch with backoff to avoid exceeding limit. Cursor opaque, validated and bound to filter/order. Snapshot IDs remain strings. No arbitrary SQL endpoint.

| Screen | User action | Pending/error behavior | Acceptance |
|---|---|---|---|
| Login | submit bootstrap secret | disable submit; generic 401; no secret logging | revoked/expired session returns login |
| Overview | select dataset/run | skeleton then real empty state; show stale indicator on fetch failure | totals from backend only |
| Dataset | upload, create contract, run, schedule | progress bytes; 413/422 field errors; 409 refresh; retry same idempotency key | raw hash and run ID visible |
| Run detail | inspect timeline/report | incremental seq; stop polling terminal; display provider mode | counts and status match API |
| Approval | approve/reject/edit with reason | show immutable revision/hash and preview; 409 reload; no optimistic success | restart-safe decision; edit new review |
| Lakehouse | compare/export snapshots | loading and invalid ID error; no fake chart | historical counts from real scan |
| Settings | inspect provider/worker | degraded warning; no credentials shown | heartbeat and configured limits actual |

Keyboard focus, accessible labels, responsive layout and error announcements required. Browser tests use real backend and isolated data root. No mock data outside explicitly labeled development fixtures.

## 7. Operational runbooks
All commands below are planned CLI interfaces, not existing executables. Codex implements and tests them. Never operate on the only copy of data during recovery tests.

| ID | Trigger | Procedure | Exit evidence |
|---|---|---|---|
| RB-001 | heartbeat >30s | pause intake; inspect process and run events; stop worker gracefully; confirm OS lock released; run doctor/reconcile; restart | heartbeat fresh, no duplicate jobs |
| RB-002 | 3 provider failures | inspect redacted error and configured model; disable provider 60s; run local smoke with synthetic data; rules mode only for allowed actions | provenance shows actual mode |
| RB-003 | ambiguous commit | freeze dataset; export intent and catalog snapshot ancestry; compare candidate hash; reconcile --run-id UUID; if uncertain keep frozen | recorded snapshot or explicit unresolved incident |
| RB-004 | free disk <1GB | stop intake and writes; inspect disk; back up to separate volume; remove only approved disposable temp files; doctor | free space above threshold, hashes valid |
| RB-005 | approval age >24h | expire pending decision atomically; close reservation; retain audit; new revision if requested | no publication for expired proposal |
| RB-006 | restore needed | stop all writers; backup --output PATH; restore --source PATH --target NEW_PATH; verify manifest, SQLite integrity, catalog paths and both snapshots; switch only with approval | measured RPO/RTO and historical scan |
| RB-007 | security incident | stop services, revoke sessions, rotate provider secret, preserve redacted evidence, review access and dependency changes | incident record and clean restart |
| RB-008 | queue >80 | pause scheduled intake, allow active work to drain; inspect oldest age; resume below threshold | no lost accepted jobs |

## 8. Phase gates and source verification
Phase 0: pin upstream commit/license, inspect scripts before execution, verify hardware, lock dependencies, run disposable PyIceberg overwrite/empty/ancestry and LangGraph interrupt/restart spikes. Record commands and exit codes. Phase 1: deterministic fixture. Phase 2: real snapshot and crash tests. Phase 3: persistent approval and real-provider smoke. Phase 4: scheduler, folder intake and multiple datasets. Phase 5: real UI. Phase 6: security, recovery, evidence and release. No phase gate may be marked passed without evidence. Research: https://docs.langchain.com/oss/python/langgraph/interrupts and https://github.com/langchain-ai/docs/blob/main/src/oss/langgraph/fault-tolerance.mdx (replay and idempotency); https://py.iceberg.apache.org/api/ and https://www.sqlite.org/wal.html are existing V2 references to validate against pinned versions. No dependency execution was performed in this document audit.
