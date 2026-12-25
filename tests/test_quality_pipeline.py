from __future__ import annotations

import csv
import json
from decimal import Decimal
from pathlib import Path

import duckdb
import pyarrow as pa
import pytest
from veriforge.cli import main
from veriforge.domain.contracts import DatasetContract
from veriforge.ingestion.parser import IngestionError, parse_source
from veriforge.ingestion.storage import store_raw_bytes
from veriforge.lakehouse.publisher import (
    canonical_candidate_hash,
    iceberg_schema_from_contract,
    schema_fingerprint,
)
from veriforge.quality.arrow import candidate_table
from veriforge.quality.engine import QualityError, run_quality_pipeline
from veriforge.quality.verification import _numeric_aggregates, verify_candidate

FIXTURES = Path(__file__).parent / "fixtures"
SALES_BYTES = (FIXTURES / "sales_v1.csv").read_bytes()
SALES_CONTRACT = DatasetContract.model_validate_json(
    (FIXTURES / "sales_contract.json").read_bytes()
)


def test_numeric_aggregation_never_interprets_field_names_as_sql() -> None:
    name = 'amount"); DROP TABLE sentinel; --'
    candidate = pa.table({name: [2, 3], "label": ["a", "b"]})
    with duckdb.connect(":memory:") as connection:
        connection.execute("CREATE TABLE sentinel AS SELECT 1 AS value")
        aggregates = _numeric_aggregates(connection, candidate)
        assert connection.execute("SELECT value FROM sentinel").fetchone() == (1,)
    assert aggregates[name] == {"non_null_count": 2, "min": "2", "max": "3", "sum": "5"}
    assert "label" not in aggregates


def test_sales_v1_acceptance_counts_and_output_hash() -> None:
    report, candidate = run_quality_pipeline(SALES_BYTES, "csv", SALES_CONTRACT)

    assert report.status == "REVIEW_REQUIRED"
    assert report.raw_rows == 10
    assert report.exact_duplicate_rows == 2
    assert report.unique_rows == 8
    assert report.missing_cells_before_dedupe == 1
    assert report.missing_rows_before_dedupe == 1
    assert report.missing_cells_after_dedupe == 1
    assert report.missing_rows_after_dedupe == 1
    assert report.candidate_rows == 7
    assert report.pending_review_rows == 1
    assert len(report.dispositions) == report.raw_rows
    assert (
        report.raw_rows
        == report.exact_duplicate_rows
        + report.candidate_rows
        + report.pending_review_rows
    )
    assert [
        row.ordinal for row in report.dispositions if row.disposition == "DUPLICATE"
    ] == [9, 10]
    assert [
        row.duplicate_of
        for row in report.dispositions
        if row.disposition == "DUPLICATE"
    ] == [
        1,
        2,
    ]
    assert (
        next(row for row in report.dispositions if row.ordinal == 8).disposition
        == "PENDING_REVIEW"
    )
    assert sum((row["amount"] for row in candidate), Decimal(0)) == Decimal(280)
    assert all(row["order_id"] != "8" for row in candidate)

    repeated_report, _ = run_quality_pipeline(SALES_BYTES, "csv", SALES_CONTRACT)
    assert repeated_report.candidate_hash == report.candidate_hash
    assert repeated_report.input_sha256 == report.input_sha256


def test_sales_v2_acceptance_fixture_is_clean_and_reconciles() -> None:
    raw = (FIXTURES / "sales_v2.csv").read_bytes()
    report, candidate = run_quality_pipeline(raw, "csv", SALES_CONTRACT)
    assert report.status == "READY"
    assert report.raw_rows == 8
    assert report.exact_duplicate_rows == 0
    assert report.candidate_rows == 8
    assert sum((row["amount"] for row in candidate), Decimal(0)) == Decimal(370)
    table = candidate_table(SALES_CONTRACT, candidate)
    fingerprint = schema_fingerprint(iceberg_schema_from_contract(SALES_CONTRACT))
    report = report.model_copy(
        update={"candidate_hash": canonical_candidate_hash(table, fingerprint)}
    )
    verification = verify_candidate(raw, "csv", report, table, fingerprint)
    assert verification["numeric_aggregates"]["amount"]["sum"] == "370.00"
    corrupted = candidate_table(
        SALES_CONTRACT, (candidate[0] | {"amount": Decimal("999.00")}, *candidate[1:])
    )
    with pytest.raises(QualityError) as error:
        verify_candidate(raw, "csv", report, corrupted, fingerprint)
    assert error.value.code == "RECONCILIATION_FAILED"


def test_customer_fixture_is_an_independent_dataset() -> None:
    contract = DatasetContract.model_validate_json(
        (FIXTURES / "customers_contract.json").read_bytes()
    )
    report, candidate = run_quality_pipeline(
        (FIXTURES / "customers.csv").read_bytes(), "csv", contract
    )
    assert report.status == "READY"
    assert report.raw_rows == 3
    assert report.candidate_rows == 3
    assert [row["customer_id"] for row in candidate] == ["A", "B", "C"]


@pytest.mark.parametrize(
    ("raw", "source_format", "code"),
    [
        (b"\xff\xfe", "csv", "INVALID_ENCODING"),
        (b"a,b\n1\n", "csv", "RAGGED_ROW"),
        (b"a,a\n1,2\n", "csv", "DUPLICATE_HEADER"),
        (b"a,b\n1,2,3\n", "csv", "RAGGED_ROW"),
        (b"[]", "json", "EMPTY_INPUT"),
        (b'[{"a":1,"a":2}]', "json", "DUPLICATE_JSON_KEY"),
        (b'[{"a":{"nested":1}}]', "json", "NESTED_JSON"),
        (b'[{"a":NaN}]', "json", "NON_FINITE_NUMBER"),
    ],
)
def test_rejects_malformed_or_unsupported_inputs(
    raw: bytes, source_format: str, code: str
) -> None:
    with pytest.raises(IngestionError) as error:
        parse_source(raw, source_format)
    assert error.value.code == code


def test_rejects_oversized_file_and_schema_drift() -> None:
    with pytest.raises(IngestionError, match="limit") as error:
        run_quality_pipeline(b"a\n1\n", "csv", SALES_CONTRACT, max_upload_bytes=2)
    assert error.value.code == "UPLOAD_TOO_LARGE"

    with pytest.raises(QualityError) as drift:
        run_quality_pipeline(b"order_id,customer_id\n1,A\n", "csv", SALES_CONTRACT)
    assert drift.value.code == "SCHEMA_DRIFT"


def test_json_flat_array_is_validated_with_typed_decimal() -> None:
    contract = DatasetContract.model_validate(
        {
            "fields": [
                {"name": "id", "type": "int64", "nullable": False},
                {
                    "name": "amount",
                    "type": "decimal",
                    "precision": 8,
                    "scale": 2,
                    "nullable": False,
                },
            ]
        }
    )
    report, rows = run_quality_pipeline(b'[{"id":1,"amount":2.50}]', "json", contract)
    assert report.status == "READY"
    assert rows == ({"id": 1, "amount": Decimal("2.50")},)


def test_whitespace_only_string_is_not_a_missing_value() -> None:
    contract = DatasetContract.model_validate(
        {"fields": [{"name": "name", "type": "string", "nullable": False}]}
    )
    report, rows = run_quality_pipeline(b"name\n  \n", "csv", contract)
    assert report.status == "READY"
    assert report.missing_cells_before_dedupe == 0
    assert rows == ({"name": "  "},)


def test_invalid_typed_value_is_flagged_without_silent_coercion() -> None:
    contract = DatasetContract.model_validate(
        {
            "fields": [
                {
                    "name": "amount",
                    "type": "decimal",
                    "precision": 8,
                    "scale": 2,
                    "nullable": False,
                }
            ]
        }
    )
    report, candidate = run_quality_pipeline(b"amount\nnot-money\n", "csv", contract)
    assert report.status == "REVIEW_REQUIRED"
    assert report.candidate_rows == 0
    assert report.pending_review_rows == 1
    assert report.violations[0].code == "INVALID_TYPE"
    assert candidate == ()


def test_raw_storage_is_content_addressed_and_immutable(tmp_path: Path) -> None:
    relative_path, digest = store_raw_bytes(tmp_path, SALES_BYTES, "csv")
    second_path, second_digest = store_raw_bytes(tmp_path, SALES_BYTES, "csv")
    stored_path = tmp_path / Path(relative_path)

    assert relative_path == second_path
    assert digest == second_digest
    assert stored_path.read_bytes() == SALES_BYTES
    assert stored_path.name == f"{digest}.csv"
    assert not list((tmp_path / "raw").glob("*.part"))


def test_storage_rejects_symlinked_raw_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_is_symlink = Path.is_symlink

    def simulate_raw_symlink(path: Path) -> bool:
        return path == tmp_path / "raw" or real_is_symlink(path)

    monkeypatch.setattr(Path, "is_symlink", simulate_raw_symlink)
    with pytest.raises(IngestionError) as error:
        store_raw_bytes(tmp_path, SALES_BYTES, "csv")
    assert error.value.code == "UNSAFE_STORAGE_PATH"


def test_demo_command_writes_real_report_and_candidate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    result = main(["demo", "--data-dir", str(tmp_path / "lakeguard")])
    assert result == 0
    printed = json.loads(capsys.readouterr().out)
    report = printed["report"]
    manifest = printed["manifest"]

    assert report["raw_rows"] == 10
    assert report["exact_duplicate_rows"] == 2
    assert report["pending_review_rows"] == 1
    assert manifest["status"] == "REVIEW_REQUIRED"
    candidate_path = tmp_path / "lakeguard" / Path(manifest["artifact_path"])
    with candidate_path.open(encoding="utf-8", newline="") as stream:
        candidate = list(csv.DictReader(stream))
    assert len(candidate) == 7
    assert sum(Decimal(row["amount"]) for row in candidate) == Decimal(280)
