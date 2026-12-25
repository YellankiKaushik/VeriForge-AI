from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

FieldType = Literal["string", "int64", "decimal", "bool", "date", "timestamp"]


class FieldContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z][A-Za-z0-9_]*$")
    type: FieldType
    nullable: bool = True
    unique: bool = False
    precision: int | None = Field(default=None, ge=1, le=38)
    scale: int | None = Field(default=None, ge=0, le=18)
    minimum: str | None = Field(default=None, alias="min", max_length=64)

    @model_validator(mode="after")
    def validate_type_options(self) -> FieldContract:
        if self.type == "decimal":
            if self.precision is None or self.scale is None or self.scale > self.precision:
                raise ValueError("decimal fields require precision and scale <= precision")
        elif self.precision is not None or self.scale is not None:
            raise ValueError("precision and scale are only valid for decimal fields")
        if self.minimum is not None and self.type not in {"int64", "decimal"}:
            raise ValueError("min is only valid for int64 and decimal fields")
        return self


class DatasetContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: Literal[1] = 1
    fields: list[FieldContract] = Field(min_length=1, max_length=200)
    schema_policy: Literal["strict"] = "strict"
    critical_rules: list[str] = Field(default_factory=list, max_length=200)
    auto_operations: list[Literal["drop_exact_duplicates"]] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_field_names(self) -> DatasetContract:
        names = [field.name for field in self.fields]
        if len(names) != len(set(names)):
            raise ValueError("field names must be unique")
        if any(name.casefold().startswith(("_veriforge", "_lakeguard")) for name in names):
            raise ValueError("field names beginning with _veriforge or _lakeguard are reserved")
        return self


class RowDisposition(BaseModel):
    ordinal: int = Field(ge=1)
    disposition: Literal["CANDIDATE", "DUPLICATE", "PENDING_REVIEW", "QUARANTINED"]
    duplicate_of: int | None = None
    issue_codes: list[str] = Field(default_factory=list)


class Violation(BaseModel):
    ordinal: int = Field(ge=1)
    field: str
    rule_id: str
    code: str


class ExecutionReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    serialization_version: Literal[1] = 1
    input_sha256: str
    source_format: Literal["csv", "json"]
    schema_hash: str
    candidate_hash: str
    status: Literal["READY", "REVIEW_REQUIRED"]
    raw_rows: int = Field(ge=0)
    exact_duplicate_rows: int = Field(ge=0)
    unique_rows: int = Field(ge=0)
    missing_cells_before_dedupe: int = Field(ge=0)
    missing_rows_before_dedupe: int = Field(ge=0)
    missing_cells_after_dedupe: int = Field(ge=0)
    missing_rows_after_dedupe: int = Field(ge=0)
    candidate_rows: int = Field(ge=0)
    pending_review_rows: int = Field(ge=0)
    field_missing_counts: dict[str, int]
    dispositions: list[RowDisposition]
    violations: list[Violation]
