from __future__ import annotations

import hashlib
import json
import socket
import sqlite3
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pytest
from sqlalchemy import func, select
from veriforge.api.security import timestamp
from veriforge.domain.contracts import DatasetContract
from veriforge.ingestion.storage import store_raw_bytes
from veriforge.lakehouse.catalog import (
    LocalSqlCatalogConfig,
    dispose_catalog,
    open_local_sql_catalog,
)
from veriforge.lakehouse.intents import SqlitePublicationIntentRepository
from veriforge.lakehouse.publisher import (
    IcebergPublisher,
    iceberg_schema_from_contract,
    table_identifier_for_dataset,
)
from veriforge.orchestration.checkpoint import SqliteGraphCheckpoint
from veriforge.orchestration.graph import GRAPH_VERSION, build_approval_wait_graph
from veriforge.persistence.backup import BackupError, create_backup, restore_backup
from veriforge.persistence.db import make_engine, make_session_factory
from veriforge.persistence.migrations import upgrade_database
from veriforge.persistence.models import (
    AuditEvent,
    Contract,
    Dataset,
    Proposal,
    Run,
    Upload,
)

NOW = datetime(2026, 12, 24, 18, 0, tzinfo=UTC)


def _contract() -> DatasetContract:
    return DatasetContract.model_validate(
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


def _candidate(contract: DatasetContract, rows: list[tuple[int, str]]) -> pa.Table:
    schema = iceberg_schema_from_contract(contract).as_arrow()
    return pa.Table.from_pylist(
        [
            {"order_id": order_id, "amount": Decimal(amount)}
            for order_id, amount in rows
        ],
        schema=schema,
    )


def _seed_state(root: Path) -> tuple[str, str, str, str, str]:
    root.mkdir(parents=True)
    (root / "bootstrap.secret").write_text(
        "synthetic-backup-test-secret", encoding="utf-8"
    )
    upgrade_database(root / "operational.sqlite")
    engine = make_engine(root / "operational.sqlite")
    session_factory = make_session_factory(engine)
    contract = _contract()
    contract_json = contract.model_dump_json()
    contract_hash = hashlib.sha256(contract_json.encode()).hexdigest()
    dataset_id = str(uuid.uuid4())
    run_ids = [str(uuid.uuid4()) for _ in range(3)]
    proposal_id = str(uuid.uuid4())
    created = timestamp(NOW)
    upload_ids = []
    for index, raw in enumerate(
        (b"version one source", b"version two source", b"pending approval source")
    ):
        raw_path, raw_hash = store_raw_bytes(root, raw, "csv")
        upload_id = str(uuid.uuid4())
        upload_ids.append(upload_id)
        with session_factory() as db:
            if index == 0:
                db.add(
                    Dataset(
                        id=dataset_id,
                        name="synthetic backup sales",
                        normalized_name="synthetic-backup-sales",
                        status="ACTIVE",
                        active_contract_version=1,
                        created_at=created,
                    )
                )
                db.flush()
                db.add(
                    Contract(
                        id=str(uuid.uuid4()),
                        dataset_id=dataset_id,
                        version=1,
                        body_json=contract_json,
                        contract_hash=contract_hash,
                        created_at=created,
                    )
                )
                db.flush()
                contract_id = db.scalar(
                    select(Contract.id).where(Contract.dataset_id == dataset_id)
                )
            db.add(
                Upload(
                    id=upload_id,
                    dataset_id=dataset_id,
                    sha256=raw_hash,
                    raw_path=raw_path,
                    bytes=len(raw),
                    format="csv",
                    created_at=created,
                )
            )
            db.flush()
            db.add(
                Run(
                    id=run_ids[index],
                    dataset_id=dataset_id,
                    upload_id=upload_id,
                    contract_id=contract_id,
                    fingerprint=hashlib.sha256(
                        f"backup-run-{index}".encode()
                    ).hexdigest(),
                    status="WAITING_APPROVAL" if index == 2 else "SUCCEEDED",
                    state_version=1,
                    run_revision=0,
                    mode="rules",
                    created_at=created,
                    updated_at=created,
                    finished_at=None if index == 2 else created,
                )
            )
            db.flush()
            if index == 2:
                db.add(
                    Proposal(
                        id=proposal_id,
                        run_id=run_ids[index],
                        revision=1,
                        operations_json="[]",
                        input_hash="1" * 64,
                        candidate_hash="2" * 64,
                        contract_hash=contract_hash,
                        proposal_hash="3" * 64,
                        simulation_json="{}",
                        status="PENDING",
                        expires_at=timestamp(NOW + timedelta(hours=1)),
                        created_at=created,
                    )
                )
                db.add(
                    AuditEvent(
                        id=str(uuid.uuid4()),
                        actor_id="synthetic-operator",
                        action="APPROVAL_REQUIRED",
                        resource_type="run",
                        resource_id=run_ids[index],
                        correlation_id=str(uuid.uuid4()),
                        result="ACCEPTED",
                        payload_json=json.dumps({"proposal_id": proposal_id}),
                        occurred_at=created,
                    )
                )
            db.commit()

    database = root / "operational.sqlite"
    connection = sqlite3.connect(database, timeout=5)
    connection.row_factory = sqlite3.Row
    publisher = IcebergPublisher(
        LocalSqlCatalogConfig(
            catalog_name="lakeguard",
            catalog_database=root / "catalog" / "catalog.sqlite",
            warehouse=root / "warehouse",
            namespace="lakeguard",
        ),
        SqlitePublicationIntentRepository(connection),
    )
    first = publisher.publish(
        dataset_id=dataset_id,
        run_id=run_ids[0],
        contract=contract,
        candidate=_candidate(contract, [(1, "10.00"), (2, "20.00")]),
    )
    publisher.publish(
        dataset_id=dataset_id,
        run_id=run_ids[1],
        contract=contract,
        candidate=_candidate(contract, [(1, "10.00"), (2, "20.00"), (3, "30.00")]),
        expected_base_snapshot_id=first.snapshot_id,
    )
    connection.close()
    engine.dispose()

    graph_config = {"configurable": {"thread_id": run_ids[2]}}
    graph_inputs = {
        "run_id": run_ids[2],
        "graph_version": GRAPH_VERSION,
        "proposal_id": proposal_id,
        "revision": 1,
        "proposal_hash": "3" * 64,
    }
    with SqliteGraphCheckpoint(root / "checkpoints" / "agents.sqlite") as checkpoint:
        graph = build_approval_wait_graph(checkpointer=checkpoint.saver)
        result = graph.invoke(graph_inputs, graph_config)
        assert result["__interrupt__"]
    (root / "artifacts" / "synthetic-report.json").parent.mkdir(
        parents=True, exist_ok=True
    )
    (root / "artifacts" / "synthetic-report.json").write_text(
        json.dumps({"run_ids": run_ids}, sort_keys=True), encoding="utf-8"
    )
    return dataset_id, run_ids[2], proposal_id, run_ids[0], run_ids[1]


def test_consistent_backup_restore_preserves_approval_checkpoint_and_iceberg_history(
    tmp_path: Path,
) -> None:
    data_root = tmp_path / "isolated-lakeguard"
    backup_root = tmp_path / "verified-backup"
    dataset_id, pending_run_id, proposal_id, first_run_id, second_run_id = _seed_state(
        data_root
    )

    backup = create_backup(data_root, backup_root, api_port=0)
    assert backup["status"] == "BACKUP_VERIFIED"
    assert backup["sqlite_online_backup_count"] == 3
    assert backup["iceberg_table_count"] == 1
    manifest = json.loads((backup_root / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["configuration"]["credential_values_in_manifest"] is False
    assert "synthetic-backup-test-secret" not in json.dumps(manifest)
    file_paths = {entry["path"] for entry in manifest["files"]}
    assert {
        "operational.sqlite",
        "catalog/catalog.sqlite",
        "checkpoints/agents.sqlite",
        "artifacts/synthetic-report.json",
    } <= file_paths
    assert "bootstrap.secret" not in file_paths
    assert any(file_path.startswith("raw/") for file_path in file_paths)

    with pytest.raises(BackupError, match="already exists"):
        restore_backup(backup_root, data_root)
    with pytest.raises(BackupError, match="absolute Iceberg file references"):
        restore_backup(backup_root, tmp_path / "relocated-lakeguard")

    moved_original = tmp_path / "isolated-lakeguard-before-restore"
    data_root.rename(moved_original)
    restored = restore_backup(backup_root, data_root)
    print(json.dumps({"backup": backup, "restore": restored}, sort_keys=True))
    assert restored["status"] == "RESTORE_VERIFIED"
    assert restored["sqlite_integrity"] == "ok"
    assert restored["file_count"] == backup["file_count"]
    assert restored["duration_seconds"] >= 0
    assert sorted(item["row_count"] for item in restored["snapshot_scans"]) == [0, 2, 3]
    by_rows = {item["row_count"]: item for item in restored["snapshot_scans"]}
    assert by_rows[2]["numeric_sums"]["amount"] == "30.00"
    assert by_rows[3]["numeric_sums"]["amount"] == "60.00"

    engine = make_engine(data_root / "operational.sqlite")
    session_factory = make_session_factory(engine)
    with session_factory() as db:
        assert db.get(Dataset, dataset_id) is not None
        assert db.get(Run, first_run_id).status == "SUCCEEDED"
        assert db.get(Run, second_run_id).status == "SUCCEEDED"
        assert db.get(Run, pending_run_id).status == "WAITING_APPROVAL"
        proposal = db.get(Proposal, proposal_id)
        assert proposal is not None and proposal.status == "PENDING"
        assert db.scalar(select(func.count()).select_from(AuditEvent)) == 1
    engine.dispose()

    graph_config = {"configurable": {"thread_id": pending_run_id}}
    with SqliteGraphCheckpoint(
        data_root / "checkpoints" / "agents.sqlite"
    ) as checkpoint:
        graph = build_approval_wait_graph(checkpointer=checkpoint.saver)
        state = graph.get_state(graph_config)
        assert state.next == ("await_decision",)
        assert state.values["proposal_id"] == proposal_id

    catalog = open_local_sql_catalog(
        LocalSqlCatalogConfig(
            catalog_name="lakeguard",
            catalog_database=data_root / "catalog" / "catalog.sqlite",
            warehouse=data_root / "warehouse",
            namespace="lakeguard",
        )
    )
    try:
        table = catalog.load_table(
            table_identifier_for_dataset(dataset_id, "lakeguard")
        )
        historical = table.scan(
            snapshot_id=int(table.metadata.snapshots[0].snapshot_id)
        ).to_arrow()
        current = table.scan().to_arrow()
        assert historical.num_rows == 2
        assert sum(historical.column("amount").to_pylist()) == Decimal("30.00")
        assert current.num_rows == 3
        assert sum(current.column("amount").to_pylist()) == Decimal("60.00")
    finally:
        dispose_catalog(catalog)


def test_backup_refuses_an_api_that_is_still_accepting_connections(
    tmp_path: Path,
) -> None:
    data_root = tmp_path / "state"
    data_root.mkdir()
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    try:
        port = listener.getsockname()[1]
        with pytest.raises(BackupError, match="API is accepting connections"):
            create_backup(data_root, tmp_path / "backup", api_port=port)
        assert not (tmp_path / "backup").exists()
    finally:
        listener.close()
