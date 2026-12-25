from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from decimal import Decimal
from typing import Any


class IngestionError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class ParsedSource:
    headers: tuple[str, ...]
    rows: tuple[tuple[Any, ...], ...]
    source_format: str


def _reject_constant(value: str) -> None:
    raise IngestionError("NON_FINITE_NUMBER", f"non-finite JSON number {value!r} is not allowed")


def _object_without_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise IngestionError("DUPLICATE_JSON_KEY", "JSON objects cannot repeat field names")
        result[key] = value
    return result


def parse_csv(raw: bytes, *, max_rows: int = 100_000, max_columns: int = 200) -> ParsedSource:
    try:
        text = raw.decode("utf-8-sig", errors="strict")
    except UnicodeDecodeError as exc:
        raise IngestionError("INVALID_ENCODING", "CSV must be valid UTF-8") from exc

    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    try:
        header = next(reader)
    except StopIteration as exc:
        raise IngestionError(
            "EMPTY_INPUT", "CSV must contain a header and at least one row"
        ) from exc
    except csv.Error as exc:
        raise IngestionError("MALFORMED_CSV", "CSV header is malformed") from exc

    if not header or len(header) > max_columns:
        raise IngestionError("INVALID_COLUMN_COUNT", "CSV must contain between 1 and 200 columns")
    if any(not name for name in header):
        raise IngestionError("EMPTY_HEADER", "CSV header names cannot be empty")
    if len(set(header)) != len(header):
        raise IngestionError("DUPLICATE_HEADER", "CSV header names must be unique")

    rows: list[tuple[str | None, ...]] = []
    try:
        for values in reader:
            if len(values) != len(header):
                raise IngestionError("RAGGED_ROW", "every CSV record must match the header width")
            rows.append(tuple(None if value == "" else value for value in values))
            if len(rows) > max_rows:
                raise IngestionError("ROW_LIMIT", f"CSV exceeds the {max_rows} row limit")
    except csv.Error as exc:
        raise IngestionError("MALFORMED_CSV", "CSV record is malformed") from exc
    if not rows:
        raise IngestionError("EMPTY_INPUT", "CSV must contain at least one data row")
    return ParsedSource(tuple(header), tuple(rows), "csv")


def parse_json(raw: bytes, *, max_rows: int = 100_000, max_columns: int = 200) -> ParsedSource:
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise IngestionError("INVALID_ENCODING", "JSON must be valid UTF-8") from exc
    try:
        value = json.loads(
            text,
            parse_float=Decimal,
            parse_int=int,
            parse_constant=_reject_constant,
            object_pairs_hook=_object_without_duplicate_keys,
        )
    except IngestionError:
        raise
    except (json.JSONDecodeError, ValueError) as exc:
        raise IngestionError("MALFORMED_JSON", "JSON must be a flat array of objects") from exc
    if not isinstance(value, list) or not value:
        raise IngestionError("EMPTY_INPUT", "JSON must be a non-empty array of objects")
    if len(value) > max_rows:
        raise IngestionError("ROW_LIMIT", f"JSON exceeds the {max_rows} row limit")
    if not all(isinstance(row, dict) for row in value):
        raise IngestionError("INVALID_JSON_ROW", "each JSON array item must be an object")

    headers = tuple(value[0].keys())
    if not headers or len(headers) > max_columns:
        raise IngestionError("INVALID_COLUMN_COUNT", "JSON must contain between 1 and 200 fields")
    if any(not isinstance(header, str) or not header for header in headers):
        raise IngestionError("INVALID_HEADER", "JSON field names must be non-empty strings")
    rows: list[tuple[Any, ...]] = []
    expected = set(headers)
    for row in value:
        if set(row) != expected:
            raise IngestionError("SCHEMA_DRIFT", "all JSON objects must have the same fields")
        for item in row.values():
            if isinstance(item, (dict, list)):
                raise IngestionError("NESTED_JSON", "nested JSON values are not supported")
        rows.append(tuple(row[header] for header in headers))
    return ParsedSource(headers, tuple(rows), "json")


def parse_source(raw: bytes, source_format: str) -> ParsedSource:
    if source_format == "csv":
        return parse_csv(raw)
    if source_format == "json":
        return parse_json(raw)
    raise IngestionError("UNSUPPORTED_FORMAT", "only CSV and JSON are supported")
