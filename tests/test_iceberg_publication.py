from __future__ import annotations

import sqlite3
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pytest
from pyiceberg.types import (
    BooleanType,
    DateType,
    DecimalType,
    LongType,
    StringType,
    TimestamptzType,
)
from veriforge.domain.contracts import DatasetContract
from veriforge.lakehouse.catalog import (
    LocalSqlCatalogConfig,
    dispose_catalog,
    open_local_sql_catalog,
)
from veriforge.lakehouse.intents import (
    PublicationIntent,
    SqlitePublicationIntentRepository,
)
from veriforge.lakehouse.publisher import (
    CandidateHashMismatchError,
    EmptyCandidateError,
    IcebergPublisher,
    RecoveryRequiredError,
    StaleBaseSnapshotError,
    canonical_candidate_hash,
    iceberg_schema_from_contract,
    schema_fingerprint,
    stable_operation_id,
    table_identifier_for_dataset,
)

DATASET_ID = "11111111-1111-1111-1111-111111111111"
RUN_V1 = "00000000-0000-0000-0000-000000000001"
RUN_V2 = "00000000-0000-0000-0000-000000000002"
RUN_EMPTY = "00000000-0000-0000-0000-000000000003"
RUN_BAD_HASH = "00000000-0000-0000-0000-000000000004"
RUN_LEDGER_OUTAGE = "00000000-0000-0000-0000-000000000005"
RUN_AMBIGUOUS = "00000000-0000-0000-0000-000000000006"
RUN_HISTORICAL = "00000000-0000-0000-0000-000000000007"
RUN_STALE_APPROVAL = "00000000-0000-0000-0000-000000000008"
EMPTY_DATASET_ID = "22222222-2222-2222-2222-222222222222"

TABLE_CONTRACT = DatasetContract.model_validate(
    {
        "version": 1,
        "fields": [
            {"name": "order_id", "type": "int64", "nullable": False},
            {
                "name": "amount",
                "type": "decimal",
                "precision": 12,
                "scale": 2,
                "nullable": False,
            },
        ],
    }
)
TABLE_SCHEMA = iceberg_schema_from_contract(TABLE_CONTRACT)
ARROW_SCHEMA = pa.schema(
    [
        pa.field("order_id", pa.int64(), nullable=False),
        pa.field("amount", pa.decimal128(12, 2), nullable=False),
    ]
)
TABLE_IDENTIFIER = table_identifier_for_dataset(DATASET_ID, "lakeguard")


def candidate(rows: list[tuple[int, str]]) -> pa.Table:
    return pa.Table.from_pylist(
        [{"order_id": key, "amount": Decimal(amount)} for key, amount in rows],
        schema=ARROW_SCHEMA,
    )


def create_intents_db(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA synchronous=FULL")
    connection.execute(
        """CREATE TABLE publications (
               run_id TEXT NOT NULL UNIQUE,
               operation_id TEXT NOT NULL UNIQUE,
               table_identifier TEXT NOT NULL,
               expected_base_snapshot_id TEXT,
               schema_fingerprint TEXT NOT NULL,
               candidate_hash TEXT NOT NULL,
               candidate_rows INTEGER NOT NULL CHECK(candidate_rows > 0),
               state TEXT NOT NULL CHECK(state IN ('INTENT','COMMITTED','RECOVERY_REQUIRED')),
               write_started_at TEXT,
               snapshot_id TEXT,
               snapshot_sequence_json TEXT NOT NULL DEFAULT '[]',
               recovery_reason TEXT,
               created_at TEXT NOT NULL,
               committed_at TEXT
           )"""
    )
    connection.commit()
    return connection


@pytest.fixture
def publisher_parts(tmp_path: Path):
    config = LocalSqlCatalogConfig(
        catalog_name="lakeguard_test",
        catalog_database=tmp_path / "catalog" / "catalog.sqlite",
        warehouse=tmp_path / "warehouse",
        namespace="lakeguard",
    )
    intents_connection = create_intents_db(tmp_path / "operational.sqlite")
    repository = SqlitePublicationIntentRepository(intents_connection)
    service = IcebergPublisher(config, repository)
    yield service, repository, config, intents_connection
    intents_connection.close()


def test_real_overwrite_history_properties_and_idempotent_replay(
    publisher_parts,
) -> None:
    service, repository, _config, _connection = publisher_parts
    v1 = candidate([(1, "10.00"), (2, "20.00")])
    v2 = candidate([(1, "11.00"), (2, "20.00"), (3, "30.00")])

    result_v1 = service.publish(
        dataset_id=DATASET_ID,
        run_id=RUN_V1,
        contract=TABLE_CONTRACT,
        candidate=v1,
    )
    assert result_v1.snapshot_id.isdecimal()
    assert result_v1.row_count == 2
    assert result_v1.candidate_hash == canonical_candidate_hash(
        v1, schema_fingerprint(TABLE_SCHEMA)
    )
    assert (
        service.scan_snapshot(TABLE_IDENTIFIER, result_v1.snapshot_id).to_pylist()
        == v1.to_pylist()
    )

    result_v2 = service.publish(
        dataset_id=DATASET_ID,
        run_id=RUN_V2,
        contract=TABLE_CONTRACT,
        candidate=v2,
        expected_base_snapshot_id=result_v1.snapshot_id,
    )
    assert result_v2.snapshot_id.isdecimal()
    assert result_v2.row_count == 3
    assert len(result_v2.snapshot_sequence) == 2
    history = service.snapshot_history(TABLE_IDENTIFIER)
    v2_sequence = [
        item for item in history if item["operation_id"] == result_v2.operation_id
    ]
    assert [item["operation"] for item in v2_sequence] == ["delete", "append"]
    assert v2_sequence[0]["parent_snapshot_id"] == result_v1.snapshot_id
    assert v2_sequence[-1]["snapshot_id"] == result_v2.snapshot_id
    assert v2_sequence[-1]["is_current"] is True
    assert all(
        item["candidate_hash"] == result_v2.candidate_hash for item in v2_sequence
    )

    historical_v1 = service.scan_snapshot(TABLE_IDENTIFIER, result_v1.snapshot_id)
    historical_v2 = service.scan_snapshot(TABLE_IDENTIFIER, result_v2.snapshot_id)
    assert historical_v1.num_rows == 2
    assert historical_v2.num_rows == 3
    assert (
        canonical_candidate_hash(historical_v1, schema_fingerprint(TABLE_SCHEMA))
        == result_v1.candidate_hash
    )
    assert (
        canonical_candidate_hash(historical_v2, schema_fingerprint(TABLE_SCHEMA))
        == result_v2.candidate_hash
    )

    replay = service.publish(
        dataset_id=DATASET_ID,
        run_id=RUN_V1,
        contract=TABLE_CONTRACT,
        candidate=v1,
    )
    assert replay.already_committed is True
    assert replay.snapshot_id == result_v1.snapshot_id
    assert len(service.snapshot_history(TABLE_IDENTIFIER)) == len(history)
    stored_v1 = repository.get(result_v1.operation_id)
    assert stored_v1 is not None and stored_v1.state == "COMMITTED"
    assert result_v1.dataset_id == DATASET_ID
    assert result_v1.layer == "silver"


def test_contract_maps_to_stable_field_ids_and_iceberg_types() -> None:
    contract = DatasetContract.model_validate(
        {
            "fields": [
                {"name": "text_value", "type": "string"},
                {"name": "integer_value", "type": "int64"},
                {
                    "name": "decimal_value",
                    "type": "decimal",
                    "precision": 12,
                    "scale": 2,
                },
                {"name": "boolean_value", "type": "bool"},
                {"name": "date_value", "type": "date"},
                {"name": "timestamp_value", "type": "timestamp"},
            ]
        }
    )
    schema = iceberg_schema_from_contract(contract)
    assert [field.field_id for field in schema.fields] == [1, 2, 3, 4, 5, 6]
    assert isinstance(schema.fields[0].field_type, StringType)
    assert isinstance(schema.fields[1].field_type, LongType)
    assert isinstance(schema.fields[2].field_type, DecimalType)
    assert isinstance(schema.fields[3].field_type, BooleanType)
    assert isinstance(schema.fields[4].field_type, DateType)
    assert isinstance(schema.fields[5].field_type, TimestamptzType)


def test_empty_candidate_is_rejected_before_table_or_intent_creation(
    publisher_parts,
) -> None:
    service, repository, config, _connection = publisher_parts
    empty = pa.Table.from_pylist([], schema=ARROW_SCHEMA)
    with pytest.raises(EmptyCandidateError):
        service.publish(
            dataset_id=EMPTY_DATASET_ID,
            run_id=RUN_EMPTY,
            contract=TABLE_CONTRACT,
            candidate=empty,
        )
    assert (
        repository.get(
            stable_operation_id(
                RUN_EMPTY,
                canonical_candidate_hash(empty, schema_fingerprint(TABLE_SCHEMA)),
            )
        )
        is None
    )
    catalog = open_local_sql_catalog(config)
    try:
        assert not catalog.namespace_exists("lakeguard")
    finally:
        dispose_catalog(catalog)


def test_candidate_hash_is_checked_before_intent(publisher_parts) -> None:
    service, repository, _config, _connection = publisher_parts
    table = candidate([(1, "10.00")])
    with pytest.raises(CandidateHashMismatchError):
        service.publish(
            dataset_id=DATASET_ID,
            run_id=RUN_BAD_HASH,
            contract=TABLE_CONTRACT,
            candidate=table,
            candidate_hash="0" * 64,
        )
    assert repository.get(stable_operation_id(RUN_BAD_HASH, "0" * 64)) is None


class FailOnceCommitRepository:
    def __init__(self, inner: SqlitePublicationIntentRepository) -> None:
        self.inner = inner
        self.fail = True

    def __getattr__(self, name: str):
        return getattr(self.inner, name)

    def mark_committed(self, operation_id: str, snapshot_id: str, snapshot_sequence):
        if self.fail:
            self.fail = False
            raise OSError("injected operational-ledger outage after catalog write")
        return self.inner.mark_committed(operation_id, snapshot_id, snapshot_sequence)


def test_restart_reconciles_catalog_commit_after_ledger_failure(
    publisher_parts,
) -> None:
    _service, repository, config, _connection = publisher_parts
    failing = FailOnceCommitRepository(repository)
    service_before_restart = IcebergPublisher(config, failing)
    rows = candidate([(1, "10.00"), (2, "20.00")])
    with pytest.raises(RecoveryRequiredError):
        service_before_restart.publish(
            dataset_id=DATASET_ID,
            run_id=RUN_LEDGER_OUTAGE,
            contract=TABLE_CONTRACT,
            candidate=rows,
        )

    stored = repository.get(
        stable_operation_id(
            RUN_LEDGER_OUTAGE,
            canonical_candidate_hash(rows, schema_fingerprint(TABLE_SCHEMA)),
        )
    )
    assert stored is not None and stored.state == "RECOVERY_REQUIRED"
    service_after_restart = IcebergPublisher(config, repository)
    result = service_after_restart.publish(
        dataset_id=DATASET_ID,
        run_id=RUN_LEDGER_OUTAGE,
        contract=TABLE_CONTRACT,
        candidate=rows,
    )
    assert result.reconciled is True
    assert result.row_count == 2
    committed = repository.get(result.operation_id)
    assert committed is not None and committed.state == "COMMITTED"
    assert committed.snapshot_id == result.snapshot_id


def test_started_write_without_tagged_snapshot_freezes_without_retry(
    publisher_parts,
) -> None:
    service, repository, config, _connection = publisher_parts
    rows = candidate([(1, "10.00")])
    candidate_hash = canonical_candidate_hash(rows, schema_fingerprint(TABLE_SCHEMA))
    operation_id = stable_operation_id(RUN_AMBIGUOUS, candidate_hash)
    intent = PublicationIntent(
        run_id=RUN_AMBIGUOUS,
        operation_id=operation_id,
        table_identifier=TABLE_IDENTIFIER,
        expected_base_snapshot_id=None,
        schema_fingerprint=schema_fingerprint(TABLE_SCHEMA),
        candidate_hash=candidate_hash,
        candidate_rows=1,
    )
    repository.create_intent(intent)
    repository.mark_write_started(operation_id)

    with pytest.raises(RecoveryRequiredError):
        service.publish(
            dataset_id=DATASET_ID,
            run_id=RUN_AMBIGUOUS,
            contract=TABLE_CONTRACT,
            candidate=rows,
        )
    stored = repository.get(operation_id)
    assert stored is not None and stored.state == "RECOVERY_REQUIRED"
    catalog = open_local_sql_catalog(config)
    try:
        assert not catalog.namespace_exists("lakeguard")
    finally:
        dispose_catalog(catalog)


def test_changed_base_snapshot_freezes_without_second_write(publisher_parts) -> None:
    service, repository, _config, _connection = publisher_parts
    first = service.publish(
        dataset_id=DATASET_ID,
        run_id=RUN_V1,
        contract=TABLE_CONTRACT,
        candidate=candidate([(1, "10.00")]),
    )
    next_candidate = candidate([(1, "11.00")])
    candidate_hash = canonical_candidate_hash(
        next_candidate, schema_fingerprint(TABLE_SCHEMA)
    )
    operation_id = stable_operation_id(RUN_V2, candidate_hash)
    repository.create_intent(
        PublicationIntent(
            run_id=RUN_V2,
            operation_id=operation_id,
            table_identifier=TABLE_IDENTIFIER,
            expected_base_snapshot_id=None,
            schema_fingerprint=schema_fingerprint(TABLE_SCHEMA),
            candidate_hash=candidate_hash,
            candidate_rows=1,
        )
    )

    with pytest.raises(RecoveryRequiredError):
        service.publish(
            dataset_id=DATASET_ID,
            run_id=RUN_V2,
            contract=TABLE_CONTRACT,
            candidate=next_candidate,
        )
    stored = repository.get(operation_id)
    assert stored is not None and stored.state == "RECOVERY_REQUIRED"
    assert stored.expected_base_snapshot_id is None
    assert (
        service.snapshot_history(TABLE_IDENTIFIER)[-1]["snapshot_id"]
        == first.snapshot_id
    )


def test_stale_approval_base_fails_before_intent_or_catalog_mutation(
    publisher_parts,
) -> None:
    service, repository, config, _connection = publisher_parts
    first = service.publish(
        dataset_id=DATASET_ID,
        run_id=RUN_V1,
        contract=TABLE_CONTRACT,
        candidate=candidate([(1, "10.00")]),
    )
    second = service.publish(
        dataset_id=DATASET_ID,
        run_id=RUN_V2,
        contract=TABLE_CONTRACT,
        candidate=candidate([(1, "11.00")]),
        expected_base_snapshot_id=first.snapshot_id,
    )
    next_candidate = candidate([(1, "12.00")])
    next_hash = canonical_candidate_hash(
        next_candidate, schema_fingerprint(TABLE_SCHEMA)
    )
    next_operation_id = stable_operation_id(RUN_STALE_APPROVAL, next_hash)
    history_before = service.snapshot_history(TABLE_IDENTIFIER)

    with pytest.raises(StaleBaseSnapshotError):
        service.publish(
            dataset_id=DATASET_ID,
            run_id=RUN_STALE_APPROVAL,
            contract=TABLE_CONTRACT,
            candidate=next_candidate,
            expected_base_snapshot_id=first.snapshot_id,
        )
    assert repository.get(next_operation_id) is None
    assert service.snapshot_history(TABLE_IDENTIFIER) == history_before
    catalog = open_local_sql_catalog(config)
    try:
        assert catalog.table_exists(TABLE_IDENTIFIER)
        assert catalog.load_table(
            TABLE_IDENTIFIER
        ).current_snapshot().snapshot_id == int(second.snapshot_id)
    finally:
        dispose_catalog(catalog)


def test_historical_scan_rejects_unknown_snapshot(publisher_parts) -> None:
    service, _repository, _config, _connection = publisher_parts
    service.publish(
        dataset_id=DATASET_ID,
        run_id=RUN_HISTORICAL,
        contract=TABLE_CONTRACT,
        candidate=candidate([(1, "10.00")]),
    )
    with pytest.raises(KeyError):
        service.scan_snapshot(TABLE_IDENTIFIER, "999999999999999999")
