# As-built interface inventory

Generated from the application routes and checked-in SQLite DDL. The OpenAPI schema contains field definitions. Dependency names identify the implemented admission boundaries. Event names below are literal calls found in source and may omit dynamically constructed events.

## HTTP routes

| Method | Path | Dependencies | Request schema | Success responses |
|---|---|---|---|---|
| GET | `/health/live` | None | None | 200 |
| GET | `/api/v1/health/ready` | None | None | 200 |
| GET | `/health/ready` | None | None | 200 |
| POST | `/api/v1/session` | get_db | LoginRequest | 204 |
| DELETE | `/api/v1/session` | csrf_operator, current_operator, get_db | None | 204 |
| POST | `/api/v1/logout` | csrf_operator, current_operator, get_db | None | 204 |
| POST | `/api/v1/datasets` | csrf_operator, current_operator, get_db | DatasetCreateRequest | 201 |
| GET | `/api/v1/datasets` | current_operator, get_db | None | 200 |
| GET | `/api/v1/datasets/{dataset_id}` | current_operator, get_db | None | 200 |
| PUT | `/api/v1/datasets/{dataset_id}/schedule` | csrf_operator, current_operator, get_db | ScheduleRequest | 200 |
| POST | `/api/v1/datasets/{dataset_id}/uploads` | csrf_operator, current_operator, get_db | Body_upload_dataset_api_v1_datasets__dataset_id__uploads_post | 201 |
| POST | `/api/v1/datasets/{dataset_id}/runs` | csrf_operator, current_operator, get_db | RunCreateRequest | 202 |
| GET | `/api/v1/runs` | current_operator, get_db | None | 200 |
| GET | `/api/v1/runs/{run_id}` | current_operator, get_db | None | 200 |
| POST | `/api/v1/runs/{run_id}/cancel` | csrf_operator, current_operator, get_db | None | 200 |
| GET | `/api/v1/runs/{run_id}/events` | current_operator, get_db | None | 200 |
| GET | `/api/v1/datasets/{dataset_id}/gold` | current_operator, get_db | None | 200 |
| GET | `/api/v1/datasets/{dataset_id}/snapshots` | current_operator, get_db | None | 200 |
| GET | `/api/v1/datasets/{dataset_id}/compare` | current_operator, get_db | None | 200 |
| GET | `/api/v1/datasets/{dataset_id}/export` | current_operator, get_db | None | 200 |
| GET | `/api/v1/runs/{run_id}/report` | current_operator, get_db | None | 200 |
| GET | `/api/v1/audit` | current_operator, get_db | None | 200 |
| GET | `/api/v1/approvals` | current_operator, get_db | None | 200 |
| POST | `/api/v1/approvals/{approval_id}/decision` | csrf_operator, current_operator, get_db | ApprovalDecisionRequest | 202 |

## Physical operational tables

Columns include SQLite types. Refer to [DDL](../database-schema.sql) for checks, defaults, triggers and complete indexes. Checkpoint and catalog databases are owned by their respective libraries.

| Table | Columns | Foreign keys | Indexes |
|---|---|---|---|
| alembic_version | version_num VARCHAR(32) | None | See DDL |
| approvals | id VARCHAR(36), proposal_id VARCHAR(36), actor_id VARCHAR(64), decision VARCHAR(16), reason VARCHAR(1000), proposal_hash VARCHAR(64), decided_at VARCHAR(32) | proposal_id → proposals.id | See DDL |
| audit_events | id VARCHAR(36), actor_id VARCHAR(64), action VARCHAR(64), resource_type VARCHAR(32), resource_id VARCHAR(128), correlation_id VARCHAR(36), result VARCHAR(16), payload_json TEXT, occurred_at VARCHAR(32) | None | ix_audit_events_time |
| contracts | id VARCHAR(36), dataset_id VARCHAR(36), version INTEGER, body_json TEXT, contract_hash VARCHAR(64), created_at VARCHAR(32) | dataset_id → datasets.id | See DDL |
| datasets | id VARCHAR(36), name VARCHAR(128), normalized_name VARCHAR(128), status VARCHAR(16), active_contract_version INTEGER, created_at VARCHAR(32) | None | See DDL |
| gold_publications | id VARCHAR(36), run_id VARCHAR(36), operation_id VARCHAR(128), table_identifier VARCHAR(256), expected_base_snapshot_id VARCHAR(32), schema_fingerprint VARCHAR(64), candidate_hash VARCHAR(64), candidate_rows INTEGER, state VARCHAR(24), write_started_at VARCHAR(32), snapshot_id VARCHAR(32), snapshot_sequence_json TEXT, recovery_reason VARCHAR(500), created_at VARCHAR(32), committed_at VARCHAR(32) | run_id → runs.id | ix_gold_publications_table_state |
| idempotency_keys | actor_id VARCHAR(64), route VARCHAR(128), key VARCHAR(128), request_hash VARCHAR(64), state VARCHAR(16), response_status INTEGER, response_json TEXT, expires_at VARCHAR(32) | None | ix_idempotency_expiry |
| jobs | id VARCHAR(36), run_id VARCHAR(36), kind VARCHAR(32), attempt_group INTEGER, state VARCHAR(16), attempts INTEGER, available_at VARCHAR(32), lease_until VARCHAR(32), lease_owner VARCHAR(128), heartbeat_at VARCHAR(32), last_error_code VARCHAR(64) | run_id → runs.id | ix_jobs_state_available |
| proposals | id VARCHAR(36), run_id VARCHAR(36), revision INTEGER, operations_json TEXT, input_hash VARCHAR(64), candidate_hash VARCHAR(64), contract_hash VARCHAR(64), proposal_hash VARCHAR(64), simulation_json TEXT, status VARCHAR(16), expires_at VARCHAR(32), created_at VARCHAR(32) | run_id → runs.id | See DDL |
| publications | id VARCHAR(36), run_id VARCHAR(36), operation_id VARCHAR(128), table_identifier VARCHAR(256), expected_base_snapshot_id VARCHAR(32), candidate_hash VARCHAR(64), state VARCHAR(24), snapshot_id VARCHAR(32), snapshot_sequence_json TEXT, committed_at VARCHAR(32), schema_fingerprint VARCHAR(64), candidate_rows INTEGER, write_started_at VARCHAR(32), recovery_reason VARCHAR(500), created_at VARCHAR(32) | run_id → runs.id | ix_publications_table_state |
| resume_intents | id VARCHAR(36), run_id VARCHAR(36), approval_id VARCHAR(36), state VARCHAR(24), created_at VARCHAR(32) | approval_id → approvals.id, run_id → runs.id | See DDL |
| run_events | id VARCHAR(36), run_id VARCHAR(36), seq INTEGER, event_type VARCHAR(64), payload_json TEXT, occurred_at VARCHAR(32) | run_id → runs.id | ix_run_events_run_seq |
| runs | id VARCHAR(36), dataset_id VARCHAR(36), upload_id VARCHAR(36), contract_id VARCHAR(36), fingerprint VARCHAR(64), status VARCHAR(24), state_version INTEGER, run_revision INTEGER, mode VARCHAR(24), counts_json TEXT, report_json TEXT, candidate_hash VARCHAR(64), error_code VARCHAR(64), created_at VARCHAR(32), updated_at VARCHAR(32), finished_at VARCHAR(32) | dataset_id → contracts.dataset_id, contract_id → contracts.id, dataset_id → uploads.dataset_id, upload_id → uploads.id | uq_runs_active_dataset, ix_runs_dataset_created |
| schedules | id VARCHAR(36), dataset_id VARCHAR(36), enabled INTEGER, interval_seconds INTEGER, next_due_at VARCHAR(32), last_trigger_at VARCHAR(32) | dataset_id → datasets.id | ix_schedules_enabled_due |
| sessions | id_hash VARCHAR(64), actor_id VARCHAR(64), csrf_hash VARCHAR(64), created_at VARCHAR(32), expires_at VARCHAR(32), last_seen_at VARCHAR(32), revoked_at VARCHAR(32) | None | ix_sessions_expiry |
| uploads | id VARCHAR(36), dataset_id VARCHAR(36), sha256 VARCHAR(64), raw_path VARCHAR(512), bytes INTEGER, format VARCHAR(8), created_at VARCHAR(32) | dataset_id → datasets.id | See DDL |

## Literal audit and run events

| Kind | Name | Source |
|---|---|---|
| _audit | SESSION_LOGIN | [backend/veriforge/api/app.py:363](../../backend/veriforge/api/app.py#L363) |
| _audit | SESSION_LOGOUT | [backend/veriforge/api/app.py:393](../../backend/veriforge/api/app.py#L393) |
| _audit | SCHEDULE_CONFIGURED | [backend/veriforge/api/app.py:563](../../backend/veriforge/api/app.py#L563) |
| _audit | UPLOAD_ACCEPTED | [backend/veriforge/api/app.py:696](../../backend/veriforge/api/app.py#L696) |
| _event | RUN_QUEUED | [backend/veriforge/api/app.py:811](../../backend/veriforge/api/app.py#L811) |
| _audit | RUN_ADMITTED | [backend/veriforge/api/app.py:812](../../backend/veriforge/api/app.py#L812) |
| _audit | SNAPSHOT_EXPORT | [backend/veriforge/api/app.py:1121](../../backend/veriforge/api/app.py#L1121) |
| _audit | DATASET_CREATE | [backend/veriforge/api/app.py:467](../../backend/veriforge/api/app.py#L467) |
| _audit | UPLOAD_DEDUPLICATED | [backend/veriforge/api/app.py:651](../../backend/veriforge/api/app.py#L651) |
| _event | RUN_CANCELLED | [backend/veriforge/api/app.py:914](../../backend/veriforge/api/app.py#L914) |
| _audit | RUN_CANCELLED | [backend/veriforge/api/app.py:915](../../backend/veriforge/api/app.py#L915) |
| _event | APPROVAL_EXPIRED | [backend/veriforge/api/app.py:1339](../../backend/veriforge/api/app.py#L1339) |
| _event | RUN_REJECTED | [backend/veriforge/api/app.py:1340](../../backend/veriforge/api/app.py#L1340) |
| _audit | APPROVAL_EXPIRED | [backend/veriforge/api/app.py:1341](../../backend/veriforge/api/app.py#L1341) |
| _event | PROPOSAL_REVISED | [backend/veriforge/api/app.py:1448](../../backend/veriforge/api/app.py#L1448) |
| _event | APPROVAL_REJECTED | [backend/veriforge/api/app.py:1466](../../backend/veriforge/api/app.py#L1466) |
| _event | RUN_REJECTED | [backend/veriforge/api/app.py:1467](../../backend/veriforge/api/app.py#L1467) |
| _event | APPROVAL_ACCEPTED | [backend/veriforge/api/app.py:1492](../../backend/veriforge/api/app.py#L1492) |
| _event | RUN_QUEUED | [backend/veriforge/api/app.py:1493](../../backend/veriforge/api/app.py#L1493) |
| _event | RUN_STARTED | [backend/veriforge/jobs/worker.py:437](../../backend/veriforge/jobs/worker.py#L437) |
| _event | RECOVERY_REQUIRED | [backend/veriforge/jobs/worker.py:673](../../backend/veriforge/jobs/worker.py#L673) |
| _audit | CHECKPOINT_RECOVERY_REQUIRED | [backend/veriforge/jobs/worker.py:674](../../backend/veriforge/jobs/worker.py#L674) |
| _event | AGENT_WORKFLOW_COMPLETED | [backend/veriforge/jobs/worker.py:693](../../backend/veriforge/jobs/worker.py#L693) |
| _audit | AGENT_WORKFLOW_COMPLETED | [backend/veriforge/jobs/worker.py:703](../../backend/veriforge/jobs/worker.py#L703) |
| _event | PROPOSAL_CREATED | [backend/veriforge/jobs/worker.py:830](../../backend/veriforge/jobs/worker.py#L830) |
| _event | RUN_WAITING_APPROVAL | [backend/veriforge/jobs/worker.py:836](../../backend/veriforge/jobs/worker.py#L836) |
| _audit | PROPOSAL_CREATED | [backend/veriforge/jobs/worker.py:842](../../backend/veriforge/jobs/worker.py#L842) |
| _event | RUN_FAILED | [backend/veriforge/jobs/worker.py:902](../../backend/veriforge/jobs/worker.py#L902) |
| _audit | RUN_FAILED | [backend/veriforge/jobs/worker.py:903](../../backend/veriforge/jobs/worker.py#L903) |
| _event | PUBLICATION_STARTING | [backend/veriforge/jobs/worker.py:937](../../backend/veriforge/jobs/worker.py#L937) |
| _event | RUN_SUCCEEDED | [backend/veriforge/jobs/worker.py:1046](../../backend/veriforge/jobs/worker.py#L1046) |
| _audit | ICEBERG_PUBLICATION_COMMITTED | [backend/veriforge/jobs/worker.py:1057](../../backend/veriforge/jobs/worker.py#L1057) |
| _event | RUN_FAILED | [backend/veriforge/jobs/worker.py:1293](../../backend/veriforge/jobs/worker.py#L1293) |
| _audit | RUN_FAILED | [backend/veriforge/jobs/worker.py:1302](../../backend/veriforge/jobs/worker.py#L1302) |
| _event | PUBLICATION_RECOVERED | [backend/veriforge/jobs/worker.py:380](../../backend/veriforge/jobs/worker.py#L380) |
| _audit | PUBLICATION_RECOVERED | [backend/veriforge/jobs/worker.py:381](../../backend/veriforge/jobs/worker.py#L381) |
| _event | RUN_REQUEUED_AFTER_RESTART | [backend/veriforge/jobs/worker.py:313](../../backend/veriforge/jobs/worker.py#L313) |
| _event | RECOVERY_REQUIRED | [backend/veriforge/jobs/worker.py:1006](../../backend/veriforge/jobs/worker.py#L1006) |
| _event | CANDIDATE_VERIFIED | [backend/veriforge/jobs/worker.py:1246](../../backend/veriforge/jobs/worker.py#L1246) |
| _event | RUN_REQUEUED_AFTER_RESTART | [backend/veriforge/jobs/worker.py:280](../../backend/veriforge/jobs/worker.py#L280) |
| _audit | PUBLICATION_REQUEUED | [backend/veriforge/jobs/worker.py:281](../../backend/veriforge/jobs/worker.py#L281) |
| _event | RECOVERY_REQUIRED | [backend/veriforge/jobs/worker.py:295](../../backend/veriforge/jobs/worker.py#L295) |
| _event | RECOVERY_REQUIRED | [backend/veriforge/jobs/worker.py:979](../../backend/veriforge/jobs/worker.py#L979) |

Event payload redaction, retention and authorization require the source and policy review described in [element records](../../ELEMENT_RECORDS.md). Tests and recovery evidence are indexed in [the release report](../evidence/rebrand-release.md).
