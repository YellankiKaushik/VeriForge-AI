from __future__ import annotations

from typing import Any

import duckdb
import pyarrow as pa
from pyarrow import types as arrow_types

from lakeguard.domain.contracts import ExecutionReport
from lakeguard.ingestion.parser import parse_source
from lakeguard.lakehouse.publisher import canonical_candidate_hash
from lakeguard.quality.engine import QualityError


def _numeric_aggregates(connection: duckdb.DuckDBPyConnection, candidate: pa.Table) -> dict:
    aggregates = {}
    for index, field in enumerate(candidate.schema):
        if not (arrow_types.is_integer(field.type) or arrow_types.is_decimal(field.type)):
            continue
        # Project by position into a fixed name so source field names never enter SQL.
        connection.register("numeric_column", pa.table({"numeric_value": candidate.column(index)}))
        try:
            count, minimum, maximum, total = connection.execute(
                "SELECT count(numeric_value), min(numeric_value), max(numeric_value), "
                "sum(numeric_value) FROM numeric_column"
            ).fetchall()[0]
            aggregates[field.name] = {
                "non_null_count": count,
                "min": str(minimum) if minimum is not None else None,
                "max": str(maximum) if maximum is not None else None,
                "sum": str(total) if total is not None else None,
            }
        except duckdb.OutOfRangeException:
            aggregates[field.name] = {"status": "NUMERIC_OVERFLOW"}
        finally:
            connection.unregister("numeric_column")
    return aggregates


def verify_candidate(
    raw: bytes,
    source_format: str,
    report: ExecutionReport,
    candidate: pa.Table,
    schema_fingerprint: str,
) -> dict[str, Any]:
    """Reconcile source ordinals and independently count the typed candidate in DuckDB."""
    source = parse_source(raw, source_format)
    ordinals = [item.ordinal for item in report.dispositions]
    if sorted(ordinals) != list(range(1, len(source.rows) + 1)):
        raise QualityError("DISPOSITION_INVARIANT", "each source row requires one disposition")
    counts = {
        kind: sum(item.disposition == kind for item in report.dispositions)
        for kind in ("CANDIDATE", "DUPLICATE", "QUARANTINED", "PENDING_REVIEW")
    }
    by_ordinal = {item.ordinal: item for item in report.dispositions}
    for item in report.dispositions:
        if item.disposition == "DUPLICATE" and (
            item.duplicate_of is None
            or item.duplicate_of >= item.ordinal
            or by_ordinal[item.duplicate_of].disposition == "DUPLICATE"
        ):
            raise QualityError("DISPOSITION_INVARIANT", "duplicate reference is invalid")
    with duckdb.connect(":memory:") as connection:
        connection.register("candidate", candidate)
        candidate_count = connection.execute("SELECT count(*) FROM candidate").fetchall()[0][0]
        numeric_aggregates = _numeric_aggregates(connection, candidate)
    if (
        counts["PENDING_REVIEW"]
        or len(source.rows) != report.raw_rows
        or counts["CANDIDATE"] != candidate_count
        or candidate_count != report.candidate_rows
        or counts["DUPLICATE"] != report.exact_duplicate_rows
        or len(source.rows) != counts["CANDIDATE"] + counts["DUPLICATE"] + counts["QUARANTINED"]
        or canonical_candidate_hash(candidate, schema_fingerprint) != report.candidate_hash
    ):
        raise QualityError("RECONCILIATION_FAILED", "candidate and source counts do not reconcile")
    return {
        "raw_rows": len(source.rows),
        "duplicate_rows": counts["DUPLICATE"],
        "quarantined_rows": counts["QUARANTINED"],
        "verified_rows": candidate_count,
        "candidate_hash": report.candidate_hash,
        "numeric_aggregates": numeric_aggregates,
        "method": "source_ordinals_and_duckdb_count_v1",
    }
