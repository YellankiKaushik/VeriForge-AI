from __future__ import annotations

import csv
import io
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from lakeguard.domain.contracts import DatasetContract


def _export_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def candidate_csv_bytes(
    contract: DatasetContract, candidate_rows: tuple[dict[str, Any], ...]
) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    names = [field.name for field in contract.fields]
    writer.writerow(names)
    for row in candidate_rows:
        writer.writerow([_export_value(row[name]) for name in names])
    return output.getvalue().encode("utf-8")


def quarantine_csv_bytes(
    headers: tuple[str, ...],
    source_rows: tuple[tuple[Any, ...], ...],
    dispositions: tuple[tuple[int, tuple[str, ...]], ...],
) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["_lakeguard_source_ordinal", *headers, "_lakeguard_reason_codes"])
    issues_by_ordinal = dict(dispositions)
    for ordinal, row in enumerate(source_rows, start=1):
        reason_codes = issues_by_ordinal.get(ordinal)
        if reason_codes is None:
            continue
        writer.writerow(
            [
                ordinal,
                *[_export_value(value) for value in row],
                ";".join(sorted(set(reason_codes))),
            ]
        )
    return output.getvalue().encode("utf-8")
