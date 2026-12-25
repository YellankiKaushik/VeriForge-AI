from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from lakeguard.api.security import timestamp
from lakeguard.config import Settings
from lakeguard.jobs.intake import FolderBinding, FolderIntakeService
from lakeguard.jobs.scheduler import ScheduleService, run_fingerprint
from lakeguard.jobs.worker import LakeGuardWorker
from lakeguard.lakehouse.catalog import LocalSqlCatalogConfig
from lakeguard.lakehouse.intents import SqlitePublicationIntentRepository
from lakeguard.lakehouse.publisher import IcebergPublisher
from lakeguard.persistence.db import make_engine, make_session_factory
from lakeguard.persistence.migrations import upgrade_database
from lakeguard.persistence.models import (
    Contract,
    Dataset,
    Job,
    Run,
    RunEvent,
    Schedule,
    Upload,
)
from sqlalchemy import func, select

NOW = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)
RAW = b"id,value\n1,10\n2,20\n"


@pytest.fixture
def state(tmp_path: Path):
    database = tmp_path / "operational.sqlite"
    upgrade_database(database)
    engine = make_engine(database)
    factory = make_session_factory(engine)
    dataset_id = str(uuid.uuid4())
    contract_id = str(uuid.uuid4())
    body = json.dumps({"version": 1, "fields": [{"name": "id", "type": "string"}]})
    with factory() as db:
        db.add(
            Dataset(
                id=dataset_id,
                name="sales",
                normalized_name="sales",
                status="ACTIVE",
                active_contract_version=1,
                created_at=timestamp(NOW),
            )
        )
        db.flush()
        db.add(
            Contract(
                id=contract_id,
                dataset_id=dataset_id,
                version=1,
                body_json=body,
                contract_hash="a" * 64,
                created_at=timestamp(NOW),
            )
        )
        db.commit()
    yield factory, dataset_id, tmp_path
    engine.dispose()


def add_upload(
    factory, dataset_id: str, raw: bytes = RAW, created_at: datetime = NOW
) -> str:
    upload_id = str(uuid.uuid4())
    digest = hashlib.sha256(raw).hexdigest()
    with factory() as db:
        db.add(
            Upload(
                id=upload_id,
                dataset_id=dataset_id,
                sha256=digest,
                raw_path=f"raw/{digest}.csv",
                bytes=len(raw),
                format="csv",
                created_at=timestamp(created_at),
            )
        )
        db.commit()
    return upload_id


def test_schedule_coalesces_missed_intervals_and_prevents_duplicate_runs(state) -> None:
    factory, dataset_id, _ = state
    add_upload(factory, dataset_id)
    service = ScheduleService(factory)
    schedule = service.configure(dataset_id, enabled=True, interval_seconds=60, now=NOW)
    assert schedule.next_due_at == timestamp(NOW + timedelta(seconds=60))
    assert service.tick(NOW + timedelta(seconds=59)) == []
    results = service.tick(NOW + timedelta(seconds=185))
    assert [result.status for result in results] == ["QUEUED"]
    with factory() as db:
        saved = db.scalar(select(Schedule).where(Schedule.dataset_id == dataset_id))
        assert saved.next_due_at == timestamp(NOW + timedelta(seconds=240))
        run = db.get(Run, results[0].run_id)
        assert run.fingerprint == run_fingerprint(
            dataset_id, hashlib.sha256(RAW).hexdigest(), "a" * 64
        )
        assert db.scalar(select(func.count()).select_from(Job)) == 1
        assert db.scalar(select(func.count()).select_from(RunEvent)) == 1
    assert service.tick(NOW + timedelta(seconds=240))[0].status == "DUPLICATE"
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Run)) == 1
        assert db.scalar(select(func.count()).select_from(Job)) == 1


def test_background_worker_executes_due_schedule_without_manual_run(state) -> None:
    factory, dataset_id, root = state
    raw = b"id\nA\nB\n"
    add_upload(factory, dataset_id, raw)
    digest = hashlib.sha256(raw).hexdigest()
    (root / "raw").mkdir()
    (root / "raw" / f"{digest}.csv").write_bytes(raw)
    ScheduleService(factory).configure(
        dataset_id,
        enabled=True,
        interval_seconds=60,
        now=datetime.now(UTC) - timedelta(seconds=61),
    )
    connection = sqlite3.connect(root / "operational.sqlite", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    publisher = IcebergPublisher(
        LocalSqlCatalogConfig(
            "lakeguard", root / "catalog" / "catalog.sqlite", root / "warehouse"
        ),
        SqlitePublicationIntentRepository(connection),
    )
    worker = LakeGuardWorker(Settings(data_root=root), factory, publisher=publisher)
    thread = threading.Thread(target=worker.run_forever)
    thread.start()
    try:
        deadline = time.monotonic() + 30
        status = None
        while time.monotonic() < deadline:
            with factory() as db:
                run = db.scalar(select(Run).where(Run.dataset_id == dataset_id))
                status = run.status if run else None
            if status in {"SUCCEEDED", "FAILED", "RECOVERY_REQUIRED"}:
                break
            time.sleep(0.1)
        assert status == "SUCCEEDED"
    finally:
        worker.request_stop()
        thread.join(timeout=30)
        connection.close()
    assert not thread.is_alive()


def test_concurrent_schedule_ticks_admit_once(state) -> None:
    factory, dataset_id, _ = state
    add_upload(factory, dataset_id)
    service = ScheduleService(factory)
    service.configure(dataset_id, enabled=True, interval_seconds=60, now=NOW)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(lambda _: service.tick(NOW + timedelta(seconds=60)), range(2))
        )
    assert sum(result.status == "QUEUED" for batch in results for result in batch) == 1
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Run)) == 1


def test_schedule_uses_latest_upload_when_timestamps_match(state) -> None:
    factory, dataset_id, _ = state
    add_upload(factory, dataset_id)
    latest_id = add_upload(factory, dataset_id, b"id,value\n3,30\n")
    service = ScheduleService(factory)
    service.configure(dataset_id, enabled=True, interval_seconds=60, now=NOW)
    result = service.tick(NOW + timedelta(seconds=60))[0]
    with factory() as db:
        assert db.get(Run, result.run_id).upload_id == latest_id


def test_schedule_waits_for_input_and_active_dataset(state) -> None:
    factory, dataset_id, _ = state
    service = ScheduleService(factory)
    service.configure(dataset_id, enabled=True, interval_seconds=60, now=NOW)
    assert service.tick(NOW + timedelta(seconds=61))[0].status == "UNAVAILABLE"
    add_upload(factory, dataset_id)
    first = service.tick(NOW + timedelta(seconds=62))[0]
    assert first.status == "QUEUED"
    add_upload(factory, dataset_id, b"id,value\n3,30\n", NOW + timedelta(seconds=63))
    assert service.tick(NOW + timedelta(seconds=120))[0].status == "DATASET_BUSY"
    with factory() as db:
        assert db.scalar(select(Schedule)).next_due_at == timestamp(
            NOW + timedelta(seconds=120)
        )
        db.get(Run, first.run_id).status = "SUCCEEDED"
        db.commit()
    assert service.tick(NOW + timedelta(seconds=121))[0].status == "QUEUED"


def test_schedule_configuration_requires_minimum_interval(state) -> None:
    factory, dataset_id, _ = state
    service = ScheduleService(factory)
    with pytest.raises(ValueError):
        service.configure(dataset_id, enabled=True, interval_seconds=59, now=NOW)
    service.configure(dataset_id, enabled=True, interval_seconds=60, now=NOW)
    service.configure(dataset_id, enabled=False, interval_seconds=60, now=NOW)
    assert service.tick(NOW + timedelta(days=1)) == []


def test_folder_intake_waits_for_stability_copies_and_deduplicates(state) -> None:
    factory, dataset_id, root = state
    inbox = root / "inbox"
    inbox.mkdir()
    source = inbox / "sales.csv"
    source.write_bytes(b"id,value\n1,10\n")
    service = FolderIntakeService(
        factory, root / "storage", (FolderBinding(dataset_id, inbox),)
    )
    assert service.tick(NOW)[0].status == "STABILIZING"
    source.write_bytes(RAW)
    assert service.tick(NOW)[0].status == "STABILIZING"
    first = service.tick(NOW)[0]
    assert first.status == "QUEUED"
    assert source.read_bytes() == RAW
    assert service.tick(NOW)[0].status == "DUPLICATE"
    with factory() as db:
        upload = db.scalar(select(Upload))
        assert (root / "storage" / upload.raw_path).read_bytes() == RAW
        assert upload.sha256 == hashlib.sha256(RAW).hexdigest()
        assert db.scalar(select(func.count()).select_from(Upload)) == 1
        assert db.scalar(select(func.count()).select_from(Run)) == 1
        assert db.scalar(select(func.count()).select_from(Job)) == 1
    restarted = FolderIntakeService(
        factory, root / "storage", (FolderBinding(dataset_id, inbox),)
    )
    assert restarted.tick(NOW)[0].status == "STABILIZING"
    assert restarted.tick(NOW)[0].status == "DUPLICATE"


def test_folder_intake_rejects_invalid_and_oversized_files_without_admission(
    state,
) -> None:
    factory, dataset_id, root = state
    inbox = root / "inbox"
    inbox.mkdir()
    (inbox / "bad.csv").write_bytes(b"a,b\n1\n")
    (inbox / "large.csv").write_bytes(b"x" * 33)
    (inbox / "ignored.txt").write_bytes(RAW)
    service = FolderIntakeService(
        factory, root / "storage", (FolderBinding(dataset_id, inbox),), max_bytes=32
    )
    service.tick(NOW)
    results = {result.file_name: result.status for result in service.tick(NOW)}
    assert results == {"bad.csv": "RAGGED_ROW", "large.csv": "INVALID_SIZE"}
    assert (inbox / "bad.csv").exists()
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Upload)) == 0
        assert db.scalar(select(func.count()).select_from(Run)) == 0


def test_folder_intake_accepts_json_and_retries_when_dataset_busy(state) -> None:
    factory, dataset_id, root = state
    inbox = root / "inbox"
    inbox.mkdir()
    source = inbox / "first.json"
    source.write_bytes(b'[{"id":"1"}]')
    service = FolderIntakeService(
        factory, root / "storage", (FolderBinding(dataset_id, inbox),)
    )
    service.tick(NOW)
    first = service.tick(NOW)[0]
    assert first.status == "QUEUED"
    source.write_bytes(b'[{"id":"2"}]')
    service.tick(NOW)
    assert service.tick(NOW)[0].status == "DATASET_BUSY"
    with factory() as db:
        db.get(Run, first.run_id).status = "SUCCEEDED"
        db.commit()
    assert service.tick(NOW)[0].status == "QUEUED"
    assert source.exists()


def test_folder_intake_same_content_is_independent_per_dataset(state) -> None:
    factory, dataset_id, root = state
    second_id = str(uuid.uuid4())
    with factory() as db:
        db.add(
            Dataset(
                id=second_id,
                name="customers",
                normalized_name="customers",
                status="ACTIVE",
                active_contract_version=1,
                created_at=timestamp(NOW),
            )
        )
        db.flush()
        db.add(
            Contract(
                id=str(uuid.uuid4()),
                dataset_id=second_id,
                version=1,
                body_json='{"fields":[{"name":"id","type":"string"}]}',
                contract_hash="b" * 64,
                created_at=timestamp(NOW),
            )
        )
        db.commit()
    first_dir, second_dir = root / "inbox-a", root / "inbox-b"
    first_dir.mkdir()
    second_dir.mkdir()
    (first_dir / "data.csv").write_bytes(RAW)
    (second_dir / "data.csv").write_bytes(RAW)
    service = FolderIntakeService(
        factory,
        root / "storage",
        (
            FolderBinding(dataset_id, first_dir),
            FolderBinding(second_id, second_dir),
        ),
    )
    service.tick(NOW)
    assert [item.status for item in service.tick(NOW)] == ["QUEUED", "QUEUED"]
    with factory() as db:
        uploads = list(db.scalars(select(Upload)))
        assert len(uploads) == 2
        assert len({upload.raw_path for upload in uploads}) == 2
        assert all(
            (root / "storage" / upload.raw_path).read_bytes() == RAW
            for upload in uploads
        )


def test_folder_binding_rejects_non_uuid_dataset_id(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        FolderBinding("../other", tmp_path)
