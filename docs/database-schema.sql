CREATE TABLE alembic_version (
	version_num VARCHAR(32) NOT NULL,
	CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

CREATE TABLE approvals (
	id VARCHAR(36) NOT NULL,
	proposal_id VARCHAR(36) NOT NULL,
	actor_id VARCHAR(64) NOT NULL,
	decision VARCHAR(16) NOT NULL,
	reason VARCHAR(1000) NOT NULL,
	proposal_hash VARCHAR(64) NOT NULL,
	decided_at VARCHAR(32) NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_approvals_proposal UNIQUE (proposal_id),
	CONSTRAINT ck_approvals_decision CHECK (decision IN ('APPROVE','REJECT','EDIT','EXPIRE')),
	FOREIGN KEY(proposal_id) REFERENCES proposals (id) ON DELETE RESTRICT
);

CREATE TABLE audit_events (
	id VARCHAR(36) NOT NULL,
	actor_id VARCHAR(64) NOT NULL,
	action VARCHAR(64) NOT NULL,
	resource_type VARCHAR(32) NOT NULL,
	resource_id VARCHAR(128) NOT NULL,
	correlation_id VARCHAR(36) NOT NULL,
	result VARCHAR(16) NOT NULL,
	payload_json TEXT NOT NULL,
	occurred_at VARCHAR(32) NOT NULL,
	PRIMARY KEY (id)
);

CREATE TABLE contracts (
	id VARCHAR(36) NOT NULL,
	dataset_id VARCHAR(36) NOT NULL,
	version INTEGER NOT NULL,
	body_json TEXT NOT NULL,
	contract_hash VARCHAR(64) NOT NULL,
	created_at VARCHAR(32) NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_contracts_dataset_version UNIQUE (dataset_id, version),
	CONSTRAINT uq_contracts_dataset_id UNIQUE (dataset_id, id),
	CONSTRAINT ck_contracts_version CHECK (version >= 1),
	FOREIGN KEY(dataset_id) REFERENCES datasets (id) ON DELETE RESTRICT
);

CREATE TABLE datasets (
	id VARCHAR(36) NOT NULL,
	name VARCHAR(128) NOT NULL,
	normalized_name VARCHAR(128) NOT NULL,
	status VARCHAR(16) NOT NULL,
	active_contract_version INTEGER NOT NULL,
	created_at VARCHAR(32) NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_datasets_normalized_name UNIQUE (normalized_name),
	CONSTRAINT ck_datasets_status CHECK (status IN ('ACTIVE','ARCHIVED')),
	CONSTRAINT ck_datasets_contract_version CHECK (active_contract_version >= 1)
);

CREATE TABLE gold_publications (
	id VARCHAR(36) NOT NULL,
	run_id VARCHAR(36) NOT NULL,
	operation_id VARCHAR(128) NOT NULL,
	table_identifier VARCHAR(256) NOT NULL,
	expected_base_snapshot_id VARCHAR(32),
	schema_fingerprint VARCHAR(64) NOT NULL,
	candidate_hash VARCHAR(64) NOT NULL,
	candidate_rows INTEGER NOT NULL,
	state VARCHAR(24) NOT NULL,
	write_started_at VARCHAR(32),
	snapshot_id VARCHAR(32),
	snapshot_sequence_json TEXT,
	recovery_reason VARCHAR(500),
	created_at VARCHAR(32),
	committed_at VARCHAR(32),
	PRIMARY KEY (id),
	CONSTRAINT ck_gold_publications_state CHECK (state IN ('INTENT','COMMITTED','RECOVERY_REQUIRED')),
	UNIQUE (run_id),
	FOREIGN KEY(run_id) REFERENCES runs (id) ON DELETE RESTRICT,
	UNIQUE (operation_id)
);

CREATE TABLE idempotency_keys (
	actor_id VARCHAR(64) NOT NULL,
	route VARCHAR(128) NOT NULL,
	"key" VARCHAR(128) NOT NULL,
	request_hash VARCHAR(64) NOT NULL,
	state VARCHAR(16) NOT NULL,
	response_status INTEGER,
	response_json TEXT,
	expires_at VARCHAR(32) NOT NULL,
	PRIMARY KEY (actor_id, route, "key"),
	CONSTRAINT ck_idempotency_state CHECK (state IN ('IN_PROGRESS','COMPLETE'))
);

CREATE TABLE jobs (
	id VARCHAR(36) NOT NULL,
	run_id VARCHAR(36) NOT NULL,
	kind VARCHAR(32) NOT NULL,
	attempt_group INTEGER NOT NULL,
	state VARCHAR(16) NOT NULL,
	attempts INTEGER NOT NULL,
	available_at VARCHAR(32) NOT NULL,
	lease_until VARCHAR(32),
	lease_owner VARCHAR(128),
	heartbeat_at VARCHAR(32),
	last_error_code VARCHAR(64),
	PRIMARY KEY (id),
	CONSTRAINT uq_jobs_run_kind_group UNIQUE (run_id, kind, attempt_group),
	CONSTRAINT ck_jobs_attempts CHECK (attempts >= 0),
	CONSTRAINT ck_jobs_state CHECK (state IN ('QUEUED','RUNNING','DONE','RETRY_WAIT','FAILED')),
	FOREIGN KEY(run_id) REFERENCES runs (id) ON DELETE RESTRICT
);

CREATE TABLE proposals (
	id VARCHAR(36) NOT NULL,
	run_id VARCHAR(36) NOT NULL,
	revision INTEGER NOT NULL,
	operations_json TEXT NOT NULL,
	input_hash VARCHAR(64) NOT NULL,
	candidate_hash VARCHAR(64) NOT NULL,
	contract_hash VARCHAR(64) NOT NULL,
	proposal_hash VARCHAR(64) NOT NULL,
	simulation_json TEXT NOT NULL,
	status VARCHAR(16) NOT NULL,
	expires_at VARCHAR(32) NOT NULL,
	created_at VARCHAR(32) NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_proposals_run_revision UNIQUE (run_id, revision),
	CONSTRAINT ck_proposals_revision CHECK (revision >= 1),
	CONSTRAINT ck_proposals_status CHECK (status IN ('PENDING','APPROVED','REJECTED','SUPERSEDED','EXPIRED')),
	FOREIGN KEY(run_id) REFERENCES runs (id) ON DELETE RESTRICT
);

CREATE TABLE "publications" (
	id VARCHAR(36) NOT NULL,
	run_id VARCHAR(36) NOT NULL,
	operation_id VARCHAR(128) NOT NULL,
	table_identifier VARCHAR(256) NOT NULL,
	expected_base_snapshot_id VARCHAR(32),
	candidate_hash VARCHAR(64) NOT NULL,
	state VARCHAR(24) DEFAULT 'INTENT' NOT NULL,
	snapshot_id VARCHAR(32),
	snapshot_sequence_json TEXT,
	committed_at VARCHAR(32),
	schema_fingerprint VARCHAR(64),
	candidate_rows INTEGER,
	write_started_at VARCHAR(32),
	recovery_reason VARCHAR(500),
	created_at VARCHAR(32),
	PRIMARY KEY (id),
	CONSTRAINT uq_publications_operation UNIQUE (operation_id),
	CONSTRAINT ck_publications_state CHECK (state IN ('INTENT','COMMITTED','RECOVERY_REQUIRED')),
	CONSTRAINT uq_publications_run UNIQUE (run_id),
	FOREIGN KEY(run_id) REFERENCES runs (id) ON DELETE RESTRICT
);

CREATE TABLE resume_intents (
	id VARCHAR(36) NOT NULL,
	run_id VARCHAR(36) NOT NULL,
	approval_id VARCHAR(36) NOT NULL,
	state VARCHAR(24) NOT NULL,
	created_at VARCHAR(32) NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_resume_intents_approval UNIQUE (approval_id),
	CONSTRAINT ck_resume_intents_state CHECK (state IN ('PENDING','CLAIMED','DONE','RECOVERY_REQUIRED')),
	FOREIGN KEY(run_id) REFERENCES runs (id) ON DELETE RESTRICT,
	FOREIGN KEY(approval_id) REFERENCES approvals (id) ON DELETE RESTRICT
);

CREATE TABLE run_events (
	id VARCHAR(36) NOT NULL,
	run_id VARCHAR(36) NOT NULL,
	seq INTEGER NOT NULL,
	event_type VARCHAR(64) NOT NULL,
	payload_json TEXT NOT NULL,
	occurred_at VARCHAR(32) NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_run_events_run_seq UNIQUE (run_id, seq),
	CONSTRAINT ck_run_events_seq CHECK (seq >= 1),
	FOREIGN KEY(run_id) REFERENCES runs (id) ON DELETE RESTRICT
);

CREATE TABLE runs (
	id VARCHAR(36) NOT NULL,
	dataset_id VARCHAR(36) NOT NULL,
	upload_id VARCHAR(36) NOT NULL,
	contract_id VARCHAR(36) NOT NULL,
	fingerprint VARCHAR(64) NOT NULL,
	status VARCHAR(24) NOT NULL,
	state_version INTEGER NOT NULL,
	run_revision INTEGER NOT NULL,
	mode VARCHAR(24) NOT NULL,
	counts_json TEXT,
	report_json TEXT,
	candidate_hash VARCHAR(64),
	error_code VARCHAR(64),
	created_at VARCHAR(32) NOT NULL,
	updated_at VARCHAR(32) NOT NULL,
	finished_at VARCHAR(32),
	PRIMARY KEY (id),
	CONSTRAINT uq_runs_fingerprint UNIQUE (fingerprint),
	FOREIGN KEY(dataset_id, upload_id) REFERENCES uploads (dataset_id, id) ON DELETE RESTRICT,
	FOREIGN KEY(dataset_id, contract_id) REFERENCES contracts (dataset_id, id) ON DELETE RESTRICT,
	CONSTRAINT ck_runs_state_version CHECK (state_version >= 0),
	CONSTRAINT ck_runs_status CHECK (status IN ('QUEUED','RUNNING','WAITING_APPROVAL','VERIFYING','PUBLISHING','SUCCEEDED','REJECTED','RETRY_WAIT','FAILED','RECOVERY_REQUIRED'))
);

CREATE TABLE schedules (
	id VARCHAR(36) NOT NULL,
	dataset_id VARCHAR(36) NOT NULL,
	enabled INTEGER NOT NULL,
	interval_seconds INTEGER NOT NULL,
	next_due_at VARCHAR(32),
	last_trigger_at VARCHAR(32),
	PRIMARY KEY (id),
	CONSTRAINT uq_schedules_dataset UNIQUE (dataset_id),
	CONSTRAINT ck_schedules_interval CHECK (interval_seconds >= 60),
	FOREIGN KEY(dataset_id) REFERENCES datasets (id) ON DELETE RESTRICT
);

CREATE TABLE sessions (
	id_hash VARCHAR(64) NOT NULL,
	actor_id VARCHAR(64) NOT NULL,
	csrf_hash VARCHAR(64) NOT NULL,
	created_at VARCHAR(32) NOT NULL,
	expires_at VARCHAR(32) NOT NULL,
	last_seen_at VARCHAR(32) NOT NULL,
	revoked_at VARCHAR(32),
	PRIMARY KEY (id_hash)
);

CREATE TABLE uploads (
	id VARCHAR(36) NOT NULL,
	dataset_id VARCHAR(36) NOT NULL,
	sha256 VARCHAR(64) NOT NULL,
	raw_path VARCHAR(512) NOT NULL,
	bytes INTEGER NOT NULL,
	format VARCHAR(8) NOT NULL,
	created_at VARCHAR(32) NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_uploads_dataset_sha256 UNIQUE (dataset_id, sha256),
	CONSTRAINT uq_uploads_dataset_id UNIQUE (dataset_id, id),
	CONSTRAINT uq_uploads_raw_path UNIQUE (raw_path),
	CONSTRAINT ck_uploads_bytes CHECK (bytes > 0 AND bytes <= 26214400),
	CONSTRAINT ck_uploads_format CHECK (format IN ('csv','json')),
	FOREIGN KEY(dataset_id) REFERENCES datasets (id) ON DELETE RESTRICT
);

CREATE INDEX ix_audit_events_time ON audit_events (occurred_at, id);

CREATE INDEX ix_gold_publications_table_state ON gold_publications (table_identifier, state);

CREATE INDEX ix_idempotency_expiry ON idempotency_keys (expires_at);

CREATE INDEX ix_jobs_state_available ON jobs (state, available_at, id);

CREATE INDEX ix_publications_table_state ON publications (table_identifier, state);

CREATE INDEX ix_run_events_run_seq ON run_events (run_id, seq);

CREATE INDEX ix_runs_dataset_created ON runs (dataset_id, created_at);

CREATE INDEX ix_schedules_enabled_due ON schedules (enabled, next_due_at);

CREATE INDEX ix_sessions_expiry ON sessions (expires_at);

CREATE UNIQUE INDEX uq_runs_active_dataset ON runs (dataset_id) WHERE status IN ('QUEUED','RUNNING','WAITING_APPROVAL','VERIFYING','PUBLISHING','RETRY_WAIT','RECOVERY_REQUIRED');
