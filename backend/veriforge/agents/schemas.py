from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

ShortId = Annotated[
    str, StringConstraints(min_length=1, max_length=96, pattern=r"^[A-Za-z0-9_.:-]+$")
]
ColumnName = Annotated[
    str, StringConstraints(min_length=1, max_length=64, pattern=r"^[A-Za-z][A-Za-z0-9_]*$")
]


class AgentContext(BaseModel):
    """Bounded, aggregate-only context; raw rows and cell values have no field here."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: UUID
    issue_ids: list[ShortId] = Field(default_factory=list, max_length=200)
    evidence_refs: list[ShortId] = Field(default_factory=list, max_length=500)
    contract_fields: list[ColumnName] = Field(default_factory=list, max_length=200)
    allowed_operations: list[
        Literal[
            "drop_exact_duplicates", "normalize_whitespace", "quarantine_by_rule", "cast_column"
        ]
    ] = Field(default_factory=list, max_length=4)
    aggregate_counts: dict[ShortId, int] = Field(default_factory=dict, max_length=100)
    decision_status: Literal["NOT_REQUIRED", "PENDING", "APPROVED", "REJECTED"] = "PENDING"
    verified_snapshot_ids: list[ShortId] = Field(default_factory=list, max_length=100)
    limitations: list[Annotated[str, StringConstraints(max_length=500)]] = Field(
        default_factory=list, max_length=50
    )

    @model_validator(mode="after")
    def validate_aggregate_counts(self) -> AgentContext:
        if any(value < 0 for value in self.aggregate_counts.values()):
            raise ValueError("aggregate counts cannot be negative")
        if len(self.contract_fields) != len(set(self.contract_fields)):
            raise ValueError("contract fields must be unique")
        if len(self.issue_ids) != len(set(self.issue_ids)):
            raise ValueError("issue identifiers must be unique")
        if len(self.evidence_refs) != len(set(self.evidence_refs)):
            raise ValueError("evidence references must be unique")
        return self


class Diagnosis(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    issue_ids: list[ShortId] = Field(default_factory=list, max_length=200)
    hypotheses: list[Annotated[str, StringConstraints(min_length=1, max_length=500)]] = Field(
        default_factory=list, max_length=20
    )
    evidence_refs: list[ShortId] = Field(default_factory=list, max_length=500)
    confidence: float | None = Field(default=None, ge=0, le=1)


class DropExactDuplicates(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal["drop_exact_duplicates"]
    operation_id: UUID
    rule_id: Literal["exact_duplicates"] = "exact_duplicates"


class NormalizeWhitespace(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal["normalize_whitespace"]
    operation_id: UUID
    column: ColumnName
    rule_id: ShortId


class QuarantineByRule(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal["quarantine_by_rule"]
    operation_id: UUID
    rule_id: ShortId


class CastColumn(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal["cast_column"]
    operation_id: UUID
    column: ColumnName
    target_type: Literal["string", "int64", "decimal", "bool", "date", "timestamp"]
    rule_id: ShortId


RepairOperation = Annotated[
    DropExactDuplicates | NormalizeWhitespace | QuarantineByRule | CastColumn,
    Field(discriminator="kind"),
]


class RemediationProposal(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    operations: list[RepairOperation] = Field(default_factory=list, max_length=20)
    rationale: Annotated[str, StringConstraints(max_length=2000)] = ""
    evidence_refs: list[ShortId] = Field(default_factory=list, max_length=500)


class AgentReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    summary: Annotated[str, StringConstraints(min_length=1, max_length=2000)]
    limitations: list[Annotated[str, StringConstraints(max_length=500)]] = Field(
        default_factory=list, max_length=50
    )
    verified_counts: dict[ShortId, int] = Field(default_factory=dict, max_length=100)
    decision_status: Literal["NOT_REQUIRED", "PENDING", "APPROVED", "REJECTED"]
    snapshot_ids: list[ShortId] = Field(default_factory=list, max_length=100)


class AgentProvenance(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    role: Literal["investigator", "remediator", "reporter"]
    provider: str
    model: str | None = None
    prompt_version: str
    mode: Literal["rules", "model"]
    latency_ms: int = Field(ge=0)
    attempts: int = Field(ge=1, le=2)
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    outcome: Literal["SUCCESS", "FAILED"]
    error_code: str | None = None
