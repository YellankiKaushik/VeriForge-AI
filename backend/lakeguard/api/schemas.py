from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from lakeguard.domain.contracts import DatasetContract


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bootstrap_secret: str = Field(min_length=32, max_length=256)


class DatasetCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=128)
    contract: DatasetContract


class DatasetResponse(BaseModel):
    id: str
    dataset_id: str
    name: str
    status: str
    contract_version: int
    contract_hash: str
    created_at: str
    contract: dict[str, object] | None = None
    schedule: dict[str, object] | None = None


class DatasetListResponse(BaseModel):
    items: list[DatasetResponse]
    next_cursor: str | None = None


class UploadResponse(BaseModel):
    upload_id: str
    sha256: str
    bytes: int
    format: Literal["csv", "json"]


class RunCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    upload_id: str
    contract_version: int = Field(ge=1)
    run_revision: int = Field(default=0, ge=0)


class RunResponse(BaseModel):
    run_id: str
    dataset_id: str
    dataset_name: str | None = None
    status: str
    counts: dict[str, int] | None = None
    mode: str
    error_code: str | None = None
    created_at: str
    finished_at: str | None = None


class EventResponse(BaseModel):
    event_id: str
    run_id: str
    seq: int
    event_type: str
    payload: dict[str, object]
    occurred_at: str


class EventListResponse(BaseModel):
    items: list[EventResponse]
    next_cursor: str | None = None


class RepairOperation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    op_id: str | None = Field(default=None, max_length=64)
    type: str = Field(min_length=1, max_length=64)
    rule_id: str | None = Field(default=None, max_length=128)
    column: str | None = Field(default=None, max_length=64)
    row_ordinals: list[int] | None = Field(default=None, max_length=100_000)
    parameters: dict[str, object] | None = None


class ApprovalDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject", "edit"]
    revision: int = Field(ge=1)
    proposal_hash: str = Field(min_length=64, max_length=71)
    reason: str = Field(min_length=1, max_length=1000)
    operations: list[RepairOperation] | None = Field(default=None, max_length=200)


class ApprovalPreview(BaseModel):
    affected_rows: int
    before_rows: int
    after_rows: int


class ApprovalProposalResponse(BaseModel):
    approval_id: str
    proposal_id: str
    run_id: str
    dataset_name: str | None = None
    revision: int
    proposal_hash: str
    status: str
    rationale: str
    operations: list[RepairOperation]
    preview: ApprovalPreview
    expires_at: str


class ApprovalListResponse(BaseModel):
    items: list[ApprovalProposalResponse]
    next_cursor: str | None = None


class ApprovalDecisionResponse(BaseModel):
    approval_id: str
    status: str


class ScheduleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    interval_seconds: int = Field(ge=60, le=31_536_000)
