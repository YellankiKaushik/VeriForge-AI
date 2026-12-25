from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from lakeguard.domain.contracts import (
    DatasetContract,
    ExecutionReport,
    RowDisposition,
    Violation,
)
from lakeguard.ingestion.parser import IngestionError, ParsedSource, parse_source

_INT64_MIN = -(2**63)
_INT64_MAX = 2**63 - 1
_DECIMAL_TEXT = re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")


class QualityError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _json_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        return {"$decimal": format(value, "f")}
    if isinstance(value, datetime):
        normalized = value.astimezone(UTC).isoformat().replace("+00:00", "Z")
        return {"$timestamp": normalized}
    if isinstance(value, date):
        return {"$date": value.isoformat()}
    return value


def _canonical_bytes(value: Any) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=_json_value,
        allow_nan=False,
    ).encode("utf-8")


def _schema_payload(contract: DatasetContract) -> dict[str, Any]:
    return contract.model_dump(mode="json", by_alias=True, exclude_none=True)


def _missing(value: Any, source_format: str) -> bool:
    return value is None or (source_format == "csv" and value == "")


def _parse_field(value: Any, field_type: str, source_format: str) -> Any:
    if value is None:
        return None
    if source_format == "csv":
        if not isinstance(value, str):
            raise ValueError("invalid source value")
        if field_type == "string":
            return value
        if field_type == "int64":
            if not re.fullmatch(r"-?(?:0|[1-9][0-9]*)", value):
                raise ValueError("invalid int64")
            parsed = int(value)
            if not _INT64_MIN <= parsed <= _INT64_MAX:
                raise ValueError("int64 out of range")
            return parsed
        if field_type == "decimal":
            if not _DECIMAL_TEXT.fullmatch(value):
                raise ValueError("invalid decimal")
            parsed_decimal = Decimal(value)
            if not parsed_decimal.is_finite():
                raise ValueError("invalid decimal")
            return parsed_decimal
        if field_type == "bool":
            if value.casefold() not in {"true", "false"}:
                raise ValueError("invalid bool")
            return value.casefold() == "true"
        if field_type == "date":
            return date.fromisoformat(value)
        if field_type == "timestamp":
            parsed_datetime = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed_datetime.tzinfo is None:
                raise ValueError("timestamp must include a UTC offset")
            return parsed_datetime.astimezone(UTC)

    if field_type == "string" and isinstance(value, str):
        return value
    if field_type == "int64" and isinstance(value, int) and not isinstance(value, bool):
        if _INT64_MIN <= value <= _INT64_MAX:
            return value
    if (
        field_type == "decimal"
        and isinstance(value, (Decimal, int))
        and not isinstance(value, bool)
    ):
        parsed_decimal = Decimal(value)
        if parsed_decimal.is_finite():
            return parsed_decimal
    if field_type == "bool" and isinstance(value, bool):
        return value
    if field_type == "date" and isinstance(value, str):
        return date.fromisoformat(value)
    if field_type == "timestamp" and isinstance(value, str):
        parsed_datetime = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed_datetime.tzinfo is not None:
            return parsed_datetime.astimezone(UTC)
    raise ValueError(f"not a {field_type}")


def _validate_value(value: Any, field: Any, source_format: str) -> tuple[Any, str | None]:
    if _missing(value, source_format):
        if not field.nullable:
            return None, "REQUIRED"
        return None, None
    try:
        typed = _parse_field(value, field.type, source_format)
    except (ValueError, InvalidOperation, OverflowError):
        return None, "INVALID_TYPE"

    if field.type == "decimal":
        decimal_value: Decimal = typed
        scale = max(0, -decimal_value.as_tuple().exponent)
        integer_digits = max(1, len(decimal_value.as_tuple().digits) - scale)
        if scale > field.scale or integer_digits + scale > field.precision:
            return None, "DECIMAL_PRECISION"
    if field.minimum is not None:
        try:
            if typed < (int(field.minimum) if field.type == "int64" else Decimal(field.minimum)):
                return None, "BELOW_MINIMUM"
        except (InvalidOperation, ValueError):
            return None, "INVALID_CONTRACT_MINIMUM"
    return typed, None


def _missing_profile(
    source: ParsedSource, field_names: tuple[str, ...]
) -> tuple[int, int, dict[str, int]]:
    counts = {name: 0 for name in field_names}
    missing_rows = 0
    for row in source.rows:
        row_missing = False
        for name, value in zip(source.headers, row, strict=True):
            if _missing(value, source.source_format):
                counts[name] = counts.get(name, 0) + 1
                row_missing = True
        if row_missing:
            missing_rows += 1
    return sum(counts.values()), missing_rows, counts


def run_quality_pipeline(
    raw: bytes,
    source_format: str,
    contract: DatasetContract,
    *,
    max_upload_bytes: int = 25 * 1024 * 1024,
) -> tuple[ExecutionReport, tuple[dict[str, Any], ...]]:
    if not raw:
        raise IngestionError("EMPTY_INPUT", "input file is empty")
    if len(raw) > max_upload_bytes:
        raise IngestionError("UPLOAD_TOO_LARGE", f"input exceeds the {max_upload_bytes}-byte limit")
    source = parse_source(raw, source_format)
    contract_names = tuple(field.name for field in contract.fields)
    if set(source.headers) != set(contract_names):
        raise QualityError("SCHEMA_DRIFT", "source fields do not match the active contract")
    if len(source.headers) != len(contract_names):
        raise QualityError("SCHEMA_DRIFT", "source field count does not match the active contract")

    input_hash = hashlib.sha256(raw).hexdigest()
    schema_hash = hashlib.sha256(_canonical_bytes(_schema_payload(contract))).hexdigest()
    missing_before, missing_rows_before, missing_counts = _missing_profile(source, source.headers)
    field_by_name = {field.name: field for field in contract.fields}
    seen_exact: dict[bytes, int] = {}
    seen_unique: dict[str, dict[bytes, int]] = {
        field.name: {} for field in contract.fields if field.unique
    }
    dispositions: list[RowDisposition] = []
    violations: list[Violation] = []
    candidate_rows: list[dict[str, Any]] = []
    unique_rows: list[tuple[int, tuple[Any, ...]]] = []

    for ordinal, values in enumerate(source.rows, start=1):
        source_map = dict(zip(source.headers, values, strict=True))
        dedupe_key = _canonical_bytes([_json_value(source_map[name]) for name in contract_names])
        duplicate_ordinal = seen_exact.get(dedupe_key)
        if duplicate_ordinal is not None:
            dispositions.append(
                RowDisposition(
                    ordinal=ordinal, disposition="DUPLICATE", duplicate_of=duplicate_ordinal
                )
            )
            continue
        seen_exact[dedupe_key] = ordinal
        unique_rows.append((ordinal, values))

        parsed: dict[str, Any] = {}
        row_codes: list[str] = []
        for name in contract_names:
            field = field_by_name[name]
            typed, error_code = _validate_value(source_map[name], field, source.source_format)
            if error_code:
                row_codes.append(error_code)
                violations.append(
                    Violation(
                        ordinal=ordinal,
                        field=name,
                        rule_id=f"field:{name}:{error_code.lower()}",
                        code=error_code,
                    )
                )
            parsed[name] = typed
        for name, index in seen_unique.items():
            typed_value = parsed.get(name)
            if typed_value is None:
                continue
            unique_key = _canonical_bytes(_json_value(typed_value))
            previous = index.get(unique_key)
            if previous is not None:
                row_codes.append("UNIQUE_CONFLICT")
                violations.append(
                    Violation(
                        ordinal=ordinal,
                        field=name,
                        rule_id=f"field:{name}:unique",
                        code="UNIQUE_CONFLICT",
                    )
                )
            else:
                index[unique_key] = ordinal

        if row_codes:
            dispositions.append(
                RowDisposition(
                    ordinal=ordinal,
                    disposition="PENDING_REVIEW",
                    issue_codes=sorted(set(row_codes)),
                )
            )
        else:
            candidate_rows.append(parsed)
            dispositions.append(RowDisposition(ordinal=ordinal, disposition="CANDIDATE"))

    missing_after = 0
    missing_rows_after = 0
    for _, values in unique_rows:
        row_missing = False
        for _name, value in zip(source.headers, values, strict=True):
            if _missing(value, source.source_format):
                missing_after += 1
                row_missing = True
        if row_missing:
            missing_rows_after += 1

    candidate_payload = {
        "serialization_version": 1,
        "schema_hash": schema_hash,
        "rows": [
            [{"name": name, "value": _json_value(row[name])} for name in contract_names]
            for row in candidate_rows
        ],
    }
    candidate_hash = hashlib.sha256(_canonical_bytes(candidate_payload)).hexdigest()
    duplicate_count = sum(item.disposition == "DUPLICATE" for item in dispositions)
    review_count = sum(item.disposition == "PENDING_REVIEW" for item in dispositions)
    report = ExecutionReport(
        input_sha256=input_hash,
        source_format=source.source_format,
        schema_hash=schema_hash,
        candidate_hash=candidate_hash,
        status="REVIEW_REQUIRED" if review_count else "READY",
        raw_rows=len(source.rows),
        exact_duplicate_rows=duplicate_count,
        unique_rows=len(unique_rows),
        missing_cells_before_dedupe=missing_before,
        missing_rows_before_dedupe=missing_rows_before,
        missing_cells_after_dedupe=missing_after,
        missing_rows_after_dedupe=missing_rows_after,
        candidate_rows=len(candidate_rows),
        pending_review_rows=review_count,
        field_missing_counts=missing_counts,
        dispositions=dispositions,
        violations=violations,
    )
    if report.raw_rows != report.exact_duplicate_rows + report.unique_rows:
        raise AssertionError("raw = duplicates + unique invariant failed")
    return report, tuple(candidate_rows)
