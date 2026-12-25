from __future__ import annotations

import hashlib
import json
import logging
import os
import subprocess
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from veriforge.api.app import create_app
from veriforge.api.security import timestamp
from veriforge.config import Settings
from veriforge.ingestion.storage import store_raw_bytes
from veriforge.lakehouse.catalog import (
    LocalSqlCatalogConfig,
    dispose_catalog,
    open_local_sql_catalog,
)
from veriforge.lakehouse.publisher import table_identifier_for_dataset
from veriforge.persistence.db import make_engine, make_session_factory
from veriforge.persistence.migrations import upgrade_database
from veriforge.persistence.models import (
    AuditEvent,
    Contract,
    Dataset,
    GoldPublication,
    Job,
    Publication,
    Run,
    RunEvent,
    Upload,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
NOW = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)
CRASH_EXIT = 73

CRASH_AFTER_PUBLISH = r"""
import os
import sqlite3
import sys
from pathlib import Path
from veriforge.config import Settings
from veriforge.jobs.worker import VeriForgeWorker
from veriforge.lakehouse.catalog import LocalSqlCatalogConfig
from veriforge.lakehouse.intents import SqlitePublicationIntentRepository
from veriforge.lakehouse.publisher import IcebergPublisher
from veriforge.persistence.db import make_engine, make_session_factory

root = Path(sys.argv[1])
settings = Settings(data_root=root)
engine = make_engine(settings.database_path)
factory = make_session_factory(engine)
connection = sqlite3.connect(settings.database_path, timeout=5, check_same_thread=False)
connection.row_factory = sqlite3.Row
connection.execute("PRAGMA foreign_keys=ON")
connection.execute("PRAGMA busy_timeout=5000")
config = LocalSqlCatalogConfig(
    catalog_name="lakeguard",
    catalog_database=root / "catalog" / "catalog.sqlite",
    warehouse=root / "warehouse",
)
class ExitBeforeLedgerCommit(SqlitePublicationIntentRepository):
    def mark_committed(self, *args, **kwargs):
        # The real catalog write and verification have completed.
        os._exit(73)

publisher = IcebergPublisher(config, ExitBeforeLedgerCommit(connection))

worker = VeriForgeWorker(
    settings, factory, worker_id="crash-test-first-process",
    publisher=publisher, slots=1,
)
worker.run_once()
raise SystemExit(74)
"""

RECOVER_ON_STARTUP = r"""
import sqlite3
import sys
from pathlib import Path
from veriforge.config import Settings
from veriforge.jobs.worker import VeriForgeWorker
from veriforge.lakehouse.catalog import LocalSqlCatalogConfig
from veriforge.lakehouse.intents import SqlitePublicationIntentRepository
from veriforge.lakehouse.publisher import IcebergPublisher
from veriforge.persistence.db import make_engine, make_session_factory

root = Path(sys.argv[1])
settings = Settings(data_root=root)
engine = make_engine(settings.database_path)
factory = make_session_factory(engine)
connection = sqlite3.connect(settings.database_path, timeout=5, check_same_thread=False)
connection.row_factory = sqlite3.Row
connection.execute("PRAGMA foreign_keys=ON")
connection.execute("PRAGMA busy_timeout=5000")
config = LocalSqlCatalogConfig(
    catalog_name="lakeguard",
    catalog_database=root / "catalog" / "catalog.sqlite",
    warehouse=root / "warehouse",
)
publisher = IcebergPublisher(config, SqlitePublicationIntentRepository(connection))
worker = VeriForgeWorker(
    settings, factory, worker_id="crash-test-restarted-process", publisher=publisher
)
with worker._lock:
    worker._recover_after_lock()
connection.close()
engine.dispose()
"""


def _run_worker_process(
    script: str, data_root: Path
) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    environment["PYTHONPATH"] = (
        str(ROOT / "backend") + os.pathsep + environment.get("PYTHONPATH", "")
    )
    return subprocess.run(
        [sys.executable, "-c", script, str(data_root)],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _seed_queued_run(tmp_path: Path):
    settings = Settings(data_root=tmp_path / "lakeguard-state")
    settings.data_root.mkdir(parents=True)
    upgrade_database(settings.database_path)
    engine = make_engine(settings.database_path)
    session_factory = make_session_factory(engine)

    dataset_id = str(uuid.uuid4())
    contract_id = str(uuid.uuid4())
    run_id = str(uuid.uuid4())
    contract_body = (FIXTURES / "sales_contract.json").read_text(encoding="utf-8")
    raw = (FIXTURES / "sales_v2.csv").read_bytes()
    contract_hash = hashlib.sha256(contract_body.encode("utf-8")).hexdigest()
    raw_path, raw_hash = store_raw_bytes(settings.data_root, raw, "csv")
    created = timestamp(NOW)

    with session_factory() as db:
        db.add(
            Dataset(
                id=dataset_id,
                name="crash recovery sales",
                normalized_name="crash-recovery-sales",
                status="ACTIVE",
                active_contract_version=1,
                created_at=created,
            )
        )
        db.flush()
        db.add(
            Contract(
                id=contract_id,
                dataset_id=dataset_id,
                version=1,
                body_json=contract_body,
                contract_hash=contract_hash,
                created_at=created,
            )
        )
        db.flush()
        upload = Upload(
            id=str(uuid.uuid4()),
            dataset_id=dataset_id,
            sha256=raw_hash,
            raw_path=raw_path,
            bytes=len(raw),
            format="csv",
            created_at=created,
        )
        db.add(upload)
        db.flush()
        db.add(
            Run(
                id=run_id,
                dataset_id=dataset_id,
                upload_id=upload.id,
                contract_id=contract_id,
                fingerprint=hashlib.sha256(f"crash-test:{run_id}".encode()).hexdigest(),
                status="QUEUED",
                state_version=0,
                run_revision=0,
                mode="rules",
                created_at=created,
                updated_at=created,
            )
        )
        db.flush()
        db.add(
            Job(
                id=str(uuid.uuid4()),
                run_id=run_id,
                kind="PROCESS",
                attempt_group=0,
                state="QUEUED",
                attempts=0,
                available_at=created,
            )
        )
        db.commit()

    return settings, engine, session_factory, dataset_id, run_id


def test_process_death_after_real_iceberg_commit_is_reconciled_on_restart(
    tmp_path: Path,
) -> None:
    settings, engine, session_factory, dataset_id, run_id = _seed_queued_run(tmp_path)

    first_process = _run_worker_process(CRASH_AFTER_PUBLISH, settings.data_root)
    assert first_process.returncode == CRASH_EXIT, (
        first_process.returncode,
        first_process.stdout,
        first_process.stderr,
    )

    with session_factory() as db:
        run = db.get(Run, run_id)
        job = db.scalar(select(Job).where(Job.run_id == run_id))
        publication = db.scalar(select(Publication).where(Publication.run_id == run_id))
        assert run is not None and run.status == "PUBLISHING"
        assert job is not None and job.state == "RUNNING"
        assert publication is not None and publication.state == "INTENT"
        assert publication.write_started_at is not None
        assert publication.snapshot_id is None
        operation_id = publication.operation_id

    table_identifier = table_identifier_for_dataset(dataset_id, "lakeguard")
    catalog_config = LocalSqlCatalogConfig(
        catalog_name="lakeguard",
        catalog_database=settings.data_root / "catalog" / "catalog.sqlite",
        warehouse=settings.data_root / "warehouse",
    )
    catalog = open_local_sql_catalog(catalog_config)
    try:
        table = catalog.load_table(table_identifier)
        snapshots_before_restart = tuple(table.metadata.snapshots)
        matching_before_restart = [
            item
            for item in snapshots_before_restart
            if item.summary.get("veriforge.operation_id") == operation_id
        ]
        assert len(matching_before_restart) == 1
        assert table.scan().to_arrow().num_rows == 8
    finally:
        dispose_catalog(catalog)

    restarted_process = _run_worker_process(RECOVER_ON_STARTUP, settings.data_root)
    assert restarted_process.returncode == 0, (
        restarted_process.returncode,
        restarted_process.stdout,
        restarted_process.stderr,
    )

    with session_factory() as db:
        run = db.get(Run, run_id)
        job = db.scalar(select(Job).where(Job.run_id == run_id))
        publication = db.scalar(select(Publication).where(Publication.run_id == run_id))
        assert run is not None and run.status == "SUCCEEDED"
        assert job is not None and job.state == "DONE"
        assert publication is not None and publication.state == "COMMITTED"
        assert publication.operation_id == operation_id
        assert publication.snapshot_id is not None
        committed_snapshot_id = publication.snapshot_id
        assert (
            db.scalar(
                select(func.count())
                .select_from(RunEvent)
                .where(RunEvent.event_type == "PUBLICATION_RECOVERED")
            )
            == 1
        )
        assert (
            db.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(AuditEvent.action == "PUBLICATION_RECOVERED")
            )
            == 1
        )

    second_restart = _run_worker_process(RECOVER_ON_STARTUP, settings.data_root)
    assert second_restart.returncode == 0, (
        second_restart.returncode,
        second_restart.stdout,
        second_restart.stderr,
    )
    catalog = open_local_sql_catalog(catalog_config)
    try:
        table = catalog.load_table(table_identifier)
        snapshots_after_restart = tuple(table.metadata.snapshots)
        matching_after_restart = [
            item
            for item in snapshots_after_restart
            if item.summary.get("veriforge.operation_id") == operation_id
        ]
        assert len(snapshots_after_restart) == len(snapshots_before_restart) == 1
        assert len(matching_after_restart) == 1
        assert str(matching_after_restart[0].snapshot_id) == committed_snapshot_id
        assert table.scan().to_arrow().num_rows == 8
        assert (
            table.scan(snapshot_id=int(committed_snapshot_id)).to_arrow().num_rows == 8
        )
        with session_factory() as db:
            assert (
                db.scalar(
                    select(func.count())
                    .select_from(AuditEvent)
                    .where(AuditEvent.action == "PUBLICATION_RECOVERED")
                )
                == 1
            )
    finally:
        dispose_catalog(catalog)
        engine.dispose()


@pytest.mark.parametrize("write_started", [False, True])
def test_process_death_before_catalog_write_has_safe_recovery(
    tmp_path: Path, write_started: bool
) -> None:
    settings, engine, session_factory, _dataset_id, run_id = _seed_queued_run(tmp_path)
    method = (
        "def mark_write_started(self, *args, **kwargs):"
        if write_started
        else "def create_intent(self, *args, **kwargs):"
    )
    original = "def mark_committed(self, *args, **kwargs):"
    crash_script = CRASH_AFTER_PUBLISH.replace(original, method).replace(
        "# The real catalog write and verification have completed.\n        os._exit(73)",
        "super()."
        + ("mark_write_started" if write_started else "create_intent")
        + "(*args, **kwargs)\n        os._exit(73)",
    )
    crashed = _run_worker_process(crash_script, settings.data_root)
    assert crashed.returncode == CRASH_EXIT, (crashed.stdout, crashed.stderr)
    with session_factory() as db:
        publication = db.scalar(select(Publication).where(Publication.run_id == run_id))
        assert publication is not None and publication.state == "INTENT"
        assert (publication.write_started_at is not None) == write_started
        operation_id = publication.operation_id

    restart = _run_worker_process(RECOVER_ON_STARTUP, settings.data_root)
    assert restart.returncode == 0, (restart.stdout, restart.stderr)
    with session_factory() as db:
        run = db.get(Run, run_id)
        job = db.scalar(select(Job).where(Job.run_id == run_id))
        assert run is not None and job is not None
        assert run.status == ("RECOVERY_REQUIRED" if write_started else "QUEUED")
        assert job.state == ("FAILED" if write_started else "QUEUED")
    run_again = RECOVER_ON_STARTUP.replace(
        "    worker._recover_after_lock()",
        "    worker._recover_after_lock()\n    worker.run_once()",
    )
    for _ in range(2):
        result = _run_worker_process(run_again, settings.data_root)
        assert result.returncode == 0, (result.stdout, result.stderr)
    with session_factory() as db:
        run = db.get(Run, run_id)
        publication = db.scalar(select(Publication).where(Publication.run_id == run_id))
        assert run is not None and publication is not None
        assert publication.operation_id == operation_id
        assert run.status == ("RECOVERY_REQUIRED" if write_started else "SUCCEEDED")
        assert publication.state == (
            "RECOVERY_REQUIRED" if write_started else "COMMITTED"
        )
    engine.dispose()


def test_process_death_after_gold_commit_reconciles_both_layers(tmp_path: Path) -> None:
    settings, engine, session_factory, dataset_id, run_id = _seed_queued_run(tmp_path)
    crash_script = CRASH_AFTER_PUBLISH.replace(
        "    def mark_committed(self, *args, **kwargs):",
        "    def for_gold(self):\n"
        "        return ExitBeforeLedgerCommit(self._connection, ledger='gold_publications')\n"
        "    def mark_committed(self, *args, **kwargs):",
    ).replace(
        "        os._exit(73)",
        "        if self._ledger == 'gold_publications':\n"
        "            os._exit(73)\n"
        "        return super().mark_committed(*args, **kwargs)",
    )
    crashed = _run_worker_process(crash_script, settings.data_root)
    assert crashed.returncode == CRASH_EXIT, (crashed.stdout, crashed.stderr)
    with session_factory() as db:
        silver = db.scalar(select(Publication).where(Publication.run_id == run_id))
        gold = db.scalar(
            select(GoldPublication).where(GoldPublication.run_id == run_id)
        )
        assert silver is not None and silver.state == "COMMITTED"
        assert gold is not None and gold.state == "INTENT" and gold.write_started_at
    for _ in range(2):
        restart = _run_worker_process(RECOVER_ON_STARTUP, settings.data_root)
        assert restart.returncode == 0, (restart.stdout, restart.stderr)
    with session_factory() as db:
        assert db.get(Run, run_id).status == "SUCCEEDED"
        gold = db.scalar(
            select(GoldPublication).where(GoldPublication.run_id == run_id)
        )
        assert gold is not None and gold.state == "COMMITTED"
    catalog = open_local_sql_catalog(
        LocalSqlCatalogConfig(
            "lakeguard",
            settings.data_root / "catalog/catalog.sqlite",
            settings.data_root / "warehouse",
        )
    )
    try:
        table = catalog.load_table(
            table_identifier_for_dataset(dataset_id, "lakeguard", "gold")
        )
        assert len(table.metadata.snapshots) == 1
        assert str(table.metadata.current_snapshot_id) == gold.snapshot_id
        row = table.scan().to_arrow().to_pylist()[0]
        assert str(row["total_amount"]) == "370.00"
        assert row["source_silver_snapshot_id"] == silver.snapshot_id
    finally:
        dispose_catalog(catalog)
        engine.dispose()


def test_process_death_after_silver_ledger_finishes_gold_on_restart(
    tmp_path: Path,
) -> None:
    settings, engine, session_factory, _dataset_id, run_id = _seed_queued_run(tmp_path)
    crash_script = CRASH_AFTER_PUBLISH.replace(
        "        os._exit(73)", "        return super().mark_committed(*args, **kwargs)"
    ).replace(
        "worker.run_once()",
        "worker._publish_gold = lambda *args: os._exit(73)\nworker.run_once()",
    )
    crashed = _run_worker_process(crash_script, settings.data_root)
    assert crashed.returncode == CRASH_EXIT, (crashed.stdout, crashed.stderr)
    with session_factory() as db:
        silver = db.scalar(select(Publication).where(Publication.run_id == run_id))
        gold = db.scalar(
            select(GoldPublication).where(GoldPublication.run_id == run_id)
        )
        assert silver is not None and silver.state == "COMMITTED"
        assert gold is None
        assert db.get(Run, run_id).status == "PUBLISHING"
    for _ in range(2):
        restart = _run_worker_process(RECOVER_ON_STARTUP, settings.data_root)
        assert restart.returncode == 0, (restart.stdout, restart.stderr)
    with session_factory() as db:
        assert db.get(Run, run_id).status == "SUCCEEDED"
        gold = db.scalar(
            select(GoldPublication).where(GoldPublication.run_id == run_id)
        )
        assert gold is not None and gold.state == "COMMITTED"
    engine.dispose()


@pytest.mark.parametrize("claimed", [False, True])
def test_cancel_only_before_worker_claim(tmp_path: Path, claimed: bool) -> None:
    settings, engine, factory, _dataset_id, run_id = _seed_queued_run(tmp_path)
    secret = "synthetic-cancel-example-123456789"
    settings.bootstrap_secret_path.write_text(secret, encoding="utf-8")
    from veriforge.jobs.worker import VeriForgeWorker

    worker = VeriForgeWorker(settings, factory)
    if claimed:
        assert worker._claim_job() is not None
    with TestClient(create_app(settings)) as client:
        origin = {"Origin": settings.allowed_origin}
        login = client.post(
            "/api/v1/session", headers=origin, json={"bootstrap_secret": secret}
        )
        assert login.status_code == 204
        headers = origin | {
            "X-CSRF-Token": login.headers["x-csrf-token"],
            "Idempotency-Key": "cancel",
        }
        response = client.post(f"/api/v1/runs/{run_id}/cancel", headers=headers)
        assert response.status_code == (409 if claimed else 200)
        if not claimed:
            replay = client.post(f"/api/v1/runs/{run_id}/cancel", headers=headers)
            assert replay.json() == response.json()
            assert not worker.run_once()
    with factory() as db:
        run = db.get(Run, run_id)
        assert run is not None
        assert run.status == ("RUNNING" if claimed else "FAILED")
        assert (
            db.scalar(select(Publication).where(Publication.run_id == run_id)) is None
        )
        assert db.scalar(
            select(func.count())
            .select_from(RunEvent)
            .where(RunEvent.run_id == run_id, RunEvent.event_type == "RUN_CANCELLED")
        ) == (0 if claimed else 1)
    engine.dispose()


def test_expired_lease_requeues_after_worker_lock_is_acquired(tmp_path: Path) -> None:
    from veriforge.jobs.worker import VeriForgeWorker

    settings, engine, factory, _dataset_id, run_id = _seed_queued_run(tmp_path)
    worker = VeriForgeWorker(settings, factory, worker_id="first-worker")
    assert worker._claim_job() is not None
    with factory() as db:
        job = db.scalar(select(Job).where(Job.run_id == run_id))
        job.lease_until = "2000-01-01T00:00:00.000000Z"
        db.commit()
    replacement = VeriForgeWorker(settings, factory, worker_id="replacement")
    with replacement._lock:
        replacement._recover_after_lock()
    with factory() as db:
        job = db.scalar(select(Job).where(Job.run_id == run_id))
        assert job is not None and job.state == "QUEUED" and job.lease_owner is None
        assert db.get(Run, run_id).status == "QUEUED"
    engine.dispose()


def test_gold_failure_does_not_mark_run_complete_and_recovers(tmp_path: Path) -> None:
    settings, engine, factory, _dataset_id, run_id = _seed_queued_run(tmp_path)
    script = CRASH_AFTER_PUBLISH.replace(
        "        os._exit(73)", "        return super().mark_committed(*args, **kwargs)"
    ).replace(
        "worker.run_once()",
        "import veriforge.jobs.worker as worker_module\n"
        "def fail_gold(*args, **kwargs):\n    raise RuntimeError('synthetic Gold failure')\n"
        "worker_module.publish_sales_gold = fail_gold\nworker.run_once()",
    )
    failed = _run_worker_process(script, settings.data_root)
    assert failed.returncode == 74, (failed.stdout, failed.stderr)
    with factory() as db:
        run = db.get(Run, run_id)
        silver = db.scalar(select(Publication).where(Publication.run_id == run_id))
        assert run is not None and run.status == "RECOVERY_REQUIRED"
        assert run.error_code == "GOLD_PUBLICATION_RECOVERY_REQUIRED"
        assert silver is not None and silver.state == "COMMITTED"
        assert (
            db.scalar(select(GoldPublication).where(GoldPublication.run_id == run_id))
            is None
        )
    restarted = _run_worker_process(RECOVER_ON_STARTUP, settings.data_root)
    assert restarted.returncode == 0, (restarted.stdout, restarted.stderr)
    with factory() as db:
        assert db.get(Run, run_id).status == "SUCCEEDED"
        assert (
            db.scalar(
                select(GoldPublication).where(GoldPublication.run_id == run_id)
            ).state
            == "COMMITTED"
        )
    engine.dispose()


@pytest.mark.parametrize("failure", ["silver", "gold"])
def test_recovery_failures_are_logged_without_exception_contents(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    failure: str,
) -> None:
    from veriforge.jobs.worker import VeriForgeWorker

    settings, engine, factory, _dataset_id, run_id = _seed_queued_run(tmp_path)
    caplog.set_level(logging.WARNING, logger="veriforge.worker")
    with factory() as db:
        run = db.get(Run, run_id)
        run.status = "PUBLISHING"
        run.candidate_hash = "a" * 64
        run.counts_json = json.dumps({"candidate_rows": 8})
        job = db.scalar(select(Job).where(Job.run_id == run_id))
        job.state = "RUNNING"
        db.add(
            Publication(
                id=str(uuid.uuid4()),
                run_id=run_id,
                operation_id="synthetic-operation",
                table_identifier="lakeguard.synthetic",
                candidate_hash="a" * 64,
                state="INTENT",
                write_started_at=timestamp(NOW),
            )
        )
        db.commit()

    def fail(*args):
        raise RuntimeError("sensitive exception details")

    publisher = SimpleNamespace(
        reconcile=fail
        if failure == "silver"
        else lambda _: SimpleNamespace(
            candidate_hash="a" * 64, row_count=8, snapshot_id="123"
        )
    )
    worker = VeriForgeWorker(settings, factory, publisher=publisher)
    monkeypatch.setattr(worker, "_publish_gold", fail)
    try:
        worker._recover_after_lock()
        event = json.loads(caplog.records[-1].getMessage())
        expected = (
            "publication_reconciliation_failed"
            if failure == "silver"
            else "gold_reconciliation_failed"
        )
        assert event["event"] == expected
        assert event["run_id"] == run_id
        assert event["error_type"] == "RuntimeError"
        assert "sensitive exception details" not in caplog.text
        with factory() as db:
            assert db.get(Run, run_id).status == "RECOVERY_REQUIRED"
    finally:
        engine.dispose()
