from __future__ import annotations

from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Dataset(Base):
    __tablename__ = "datasets"
    __table_args__ = (
        UniqueConstraint("normalized_name", name="uq_datasets_normalized_name"),
        CheckConstraint("status IN ('ACTIVE','ARCHIVED')", name="ck_datasets_status"),
        CheckConstraint("active_contract_version >= 1", name="ck_datasets_contract_version"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ACTIVE")
    active_contract_version: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False)


class Contract(Base):
    __tablename__ = "contracts"
    __table_args__ = (
        UniqueConstraint("dataset_id", "version", name="uq_contracts_dataset_version"),
        UniqueConstraint("dataset_id", "id", name="uq_contracts_dataset_id"),
        CheckConstraint("version >= 1", name="ck_contracts_version"),
        ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="RESTRICT"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(36), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    body_json: Mapped[str] = mapped_column(Text, nullable=False)
    contract_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False)


class Upload(Base):
    __tablename__ = "uploads"
    __table_args__ = (
        UniqueConstraint("dataset_id", "sha256", name="uq_uploads_dataset_sha256"),
        UniqueConstraint("dataset_id", "id", name="uq_uploads_dataset_id"),
        UniqueConstraint("raw_path", name="uq_uploads_raw_path"),
        CheckConstraint("bytes > 0 AND bytes <= 26214400", name="ck_uploads_bytes"),
        CheckConstraint("format IN ('csv','json')", name="ck_uploads_format"),
        ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="RESTRICT"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(36), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_path: Mapped[str] = mapped_column(String(512), nullable=False)
    bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    format: Mapped[str] = mapped_column(String(8), nullable=False)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False)


class Run(Base):
    __tablename__ = "runs"
    __table_args__ = (
        UniqueConstraint("fingerprint", name="uq_runs_fingerprint"),
        ForeignKeyConstraint(
            ["dataset_id", "upload_id"],
            ["uploads.dataset_id", "uploads.id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "contract_id"],
            ["contracts.dataset_id", "contracts.id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint("state_version >= 0", name="ck_runs_state_version"),
        CheckConstraint(
            "status IN ('QUEUED','RUNNING','WAITING_APPROVAL','VERIFYING','PUBLISHING',"
            "'SUCCEEDED','REJECTED','RETRY_WAIT','FAILED','RECOVERY_REQUIRED')",
            name="ck_runs_status",
        ),
        Index(
            "uq_runs_active_dataset",
            "dataset_id",
            unique=True,
            sqlite_where=text(
                "status IN ('QUEUED','RUNNING','WAITING_APPROVAL','VERIFYING','PUBLISHING',"
                "'RETRY_WAIT','RECOVERY_REQUIRED')"
            ),
        ),
        Index("ix_runs_dataset_created", "dataset_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(36), nullable=False)
    upload_id: Mapped[str] = mapped_column(String(36), nullable=False)
    contract_id: Mapped[str] = mapped_column(String(36), nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    state_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    run_revision: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    mode: Mapped[str] = mapped_column(String(24), nullable=False, default="rules")
    counts_json: Mapped[str | None] = mapped_column(Text)
    report_json: Mapped[str | None] = mapped_column(Text)
    candidate_hash: Mapped[str | None] = mapped_column(String(64))
    error_code: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[str] = mapped_column(String(32), nullable=False)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False)
    finished_at: Mapped[str | None] = mapped_column(String(32))


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("run_id", "kind", "attempt_group", name="uq_jobs_run_kind_group"),
        CheckConstraint("attempts >= 0", name="ck_jobs_attempts"),
        CheckConstraint(
            "state IN ('QUEUED','RUNNING','DONE','RETRY_WAIT','FAILED')",
            name="ck_jobs_state",
        ),
        ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="RESTRICT"),
        Index("ix_jobs_state_available", "state", "available_at", "id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(36), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False, default="PROCESS")
    attempt_group: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    state: Mapped[str] = mapped_column(String(16), nullable=False, default="QUEUED")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    available_at: Mapped[str] = mapped_column(String(32), nullable=False)
    lease_until: Mapped[str | None] = mapped_column(String(32))
    lease_owner: Mapped[str | None] = mapped_column(String(128))
    heartbeat_at: Mapped[str | None] = mapped_column(String(32))
    last_error_code: Mapped[str | None] = mapped_column(String(64))


class Proposal(Base):
    __tablename__ = "proposals"
    __table_args__ = (
        UniqueConstraint("run_id", "revision", name="uq_proposals_run_revision"),
        CheckConstraint("revision >= 1", name="ck_proposals_revision"),
        CheckConstraint(
            "status IN ('PENDING','APPROVED','REJECTED','SUPERSEDED','EXPIRED')",
            name="ck_proposals_status",
        ),
        ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="RESTRICT"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(36), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    operations_json: Mapped[str] = mapped_column(Text, nullable=False)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    candidate_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    contract_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    proposal_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    simulation_json: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="PENDING")
    expires_at: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False)


class Approval(Base):
    __tablename__ = "approvals"
    __table_args__ = (
        UniqueConstraint("proposal_id", name="uq_approvals_proposal"),
        CheckConstraint(
            "decision IN ('APPROVE','REJECT','EDIT','EXPIRE')", name="ck_approvals_decision"
        ),
        ForeignKeyConstraint(["proposal_id"], ["proposals.id"], ondelete="RESTRICT"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    proposal_id: Mapped[str] = mapped_column(String(36), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
    proposal_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    decided_at: Mapped[str] = mapped_column(String(32), nullable=False)


class ResumeIntent(Base):
    __tablename__ = "resume_intents"
    __table_args__ = (
        UniqueConstraint("approval_id", name="uq_resume_intents_approval"),
        CheckConstraint(
            "state IN ('PENDING','CLAIMED','DONE','RECOVERY_REQUIRED')",
            name="ck_resume_intents_state",
        ),
        ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(["approval_id"], ["approvals.id"], ondelete="RESTRICT"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(36), nullable=False)
    approval_id: Mapped[str] = mapped_column(String(36), nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False, default="PENDING")
    created_at: Mapped[str] = mapped_column(String(32), nullable=False)


class Publication(Base):
    __tablename__ = "publications"
    __table_args__ = (
        UniqueConstraint("run_id", name="uq_publications_run"),
        UniqueConstraint("operation_id", name="uq_publications_operation"),
        CheckConstraint(
            "state IN ('INTENT','COMMITTED','RECOVERY_REQUIRED')",
            name="ck_publications_state",
        ),
        ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="RESTRICT"),
        Index("ix_publications_table_state", "table_identifier", "state"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(36), nullable=False)
    operation_id: Mapped[str] = mapped_column(String(128), nullable=False)
    table_identifier: Mapped[str] = mapped_column(String(256), nullable=False)
    expected_base_snapshot_id: Mapped[str | None] = mapped_column(String(32))
    schema_fingerprint: Mapped[str | None] = mapped_column(String(64))
    candidate_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    candidate_rows: Mapped[int | None] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(24), nullable=False, default="INTENT")
    write_started_at: Mapped[str | None] = mapped_column(String(32))
    snapshot_id: Mapped[str | None] = mapped_column(String(32))
    snapshot_sequence_json: Mapped[str | None] = mapped_column(Text)
    recovery_reason: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[str | None] = mapped_column(String(32))
    committed_at: Mapped[str | None] = mapped_column(String(32))


class GoldPublication(Base):
    __tablename__ = "gold_publications"
    __table_args__ = (
        UniqueConstraint("run_id", name="uq_gold_publications_run"),
        UniqueConstraint("operation_id", name="uq_gold_publications_operation"),
        CheckConstraint(
            "state IN ('INTENT','COMMITTED','RECOVERY_REQUIRED')",
            name="ck_gold_publications_state",
        ),
        ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="RESTRICT"),
        Index("ix_gold_publications_table_state", "table_identifier", "state"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(36), nullable=False)
    operation_id: Mapped[str] = mapped_column(String(128), nullable=False)
    table_identifier: Mapped[str] = mapped_column(String(256), nullable=False)
    expected_base_snapshot_id: Mapped[str | None] = mapped_column(String(32))
    schema_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    candidate_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    candidate_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False)
    write_started_at: Mapped[str | None] = mapped_column(String(32))
    snapshot_id: Mapped[str | None] = mapped_column(String(32))
    snapshot_sequence_json: Mapped[str | None] = mapped_column(Text)
    recovery_reason: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[str | None] = mapped_column(String(32))
    committed_at: Mapped[str | None] = mapped_column(String(32))


class RunEvent(Base):
    __tablename__ = "run_events"
    __table_args__ = (
        UniqueConstraint("run_id", "seq", name="uq_run_events_run_seq"),
        CheckConstraint("seq >= 1", name="ck_run_events_seq"),
        ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="RESTRICT"),
        Index("ix_run_events_run_seq", "run_id", "seq"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(36), nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    occurred_at: Mapped[str] = mapped_column(String(32), nullable=False)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_events_time", "occurred_at", "id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(32), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(128), nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(36), nullable=False)
    result: Mapped[str] = mapped_column(String(16), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    occurred_at: Mapped[str] = mapped_column(String(32), nullable=False)


class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"
    __table_args__ = (
        CheckConstraint("state IN ('IN_PROGRESS','COMPLETE')", name="ck_idempotency_state"),
        Index("ix_idempotency_expiry", "expires_at"),
    )

    actor_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    route: Mapped[str] = mapped_column(String(128), primary_key=True)
    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False, default="IN_PROGRESS")
    response_status: Mapped[int | None] = mapped_column(Integer)
    response_json: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[str] = mapped_column(String(32), nullable=False)


class OperatorSession(Base):
    __tablename__ = "sessions"
    __table_args__ = (Index("ix_sessions_expiry", "expires_at"),)

    id_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    csrf_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False)
    expires_at: Mapped[str] = mapped_column(String(32), nullable=False)
    last_seen_at: Mapped[str] = mapped_column(String(32), nullable=False)
    revoked_at: Mapped[str | None] = mapped_column(String(32))


class Schedule(Base):
    __tablename__ = "schedules"
    __table_args__ = (
        UniqueConstraint("dataset_id", name="uq_schedules_dataset"),
        CheckConstraint("interval_seconds >= 60", name="ck_schedules_interval"),
        ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="RESTRICT"),
        Index("ix_schedules_enabled_due", "enabled", "next_due_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(36), nullable=False)
    enabled: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    interval_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    next_due_at: Mapped[str | None] = mapped_column(String(32))
    last_trigger_at: Mapped[str | None] = mapped_column(String(32))
