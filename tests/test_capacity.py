from __future__ import annotations

import hashlib
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from lakeguard.api.app import create_app
from lakeguard.api.security import timestamp
from lakeguard.config import Settings
from lakeguard.ingestion.parser import IngestionError, parse_csv
from lakeguard.jobs.locking import WorkerAlreadyRunning, WorkerLock
from lakeguard.jobs.scheduler import QUEUE_LIMIT, admit_automatic_run
from lakeguard.persistence.db import make_engine, make_session_factory
from lakeguard.persistence.migrations import upgrade_database
from lakeguard.persistence.models import Contract, Dataset, Job, Run, Upload
from sqlalchemy import func, select, text


def test_concurrent_admission_and_queue_bound(tmp_path: Path) -> None:
    database = tmp_path / "operational.sqlite"
    upgrade_database(database)
    engine = make_engine(database)
    factory = make_session_factory(engine)
    now = datetime.now(UTC)
    created = timestamp(now)
    dataset_ids = [str(uuid.uuid4()) for _ in range(QUEUE_LIMIT + 1)]
    upload_ids = [str(uuid.uuid4()) for _ in dataset_ids]
    with factory() as db:
        db.add_all(
            Dataset(
                id=id_,
                name=f"dataset {i}",
                normalized_name=f"dataset-{i}",
                status="ACTIVE",
                active_contract_version=1,
                created_at=created,
            )
            for i, id_ in enumerate(dataset_ids)
        )
        db.flush()
        db.add_all(
            Contract(
                id=str(uuid.uuid4()),
                dataset_id=id_,
                version=1,
                body_json="{}",
                contract_hash="a" * 64,
                created_at=created,
            )
            for id_ in dataset_ids
        )
        db.add_all(
            Upload(
                id=upload_ids[i],
                dataset_id=id_,
                sha256=hashlib.sha256(id_.encode()).hexdigest(),
                raw_path=f"raw/{i}.csv",
                bytes=10,
                format="csv",
                created_at=created,
            )
            for i, id_ in enumerate(dataset_ids)
        )
        db.commit()

    def admit(index: int) -> str:
        with factory() as db:
            db.execute(text("BEGIN IMMEDIATE"))
            result = admit_automatic_run(
                db,
                dataset=db.get(Dataset, dataset_ids[index]),
                upload=db.get(Upload, upload_ids[index]),
                now=now,
                source="capacity-test",
            )
            db.commit()
            return result.status

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(admit, [0] * 8 + list(range(1, QUEUE_LIMIT))))
    assert outcomes.count("QUEUED") == QUEUE_LIMIT
    assert outcomes.count("DUPLICATE") == 7
    assert admit(QUEUE_LIMIT) == "QUEUE_FULL"
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Run)) == QUEUE_LIMIT
        assert db.scalar(select(func.count()).select_from(Job)) == QUEUE_LIMIT
    print(
        f"Concurrent admission: {QUEUE_LIMIT} queued, 7 duplicates, full rejected; "
        f"{time.perf_counter() - started:.3f}s"
    )
    engine.dispose()


def test_parser_boundaries_and_worker_lock(tmp_path: Path) -> None:
    started = time.perf_counter()
    source = b"id\n" + b"1\n" * 100_000
    assert len(parse_csv(source).rows) == 100_000
    with pytest.raises(IngestionError) as rows_error:
        parse_csv(source + b"1\n")
    assert rows_error.value.code == "ROW_LIMIT"
    columns = [f"c{i}" for i in range(200)]
    assert (
        len(
            parse_csv(
                (",".join(columns) + "\n" + ",".join(["1"] * 200)).encode()
            ).headers
        )
        == 200
    )
    with pytest.raises(IngestionError) as columns_error:
        parse_csv((",".join(columns + ["extra"]) + "\n").encode())
    assert columns_error.value.code == "INVALID_COLUMN_COUNT"
    lock_path = tmp_path / "worker.lock"
    with (
        WorkerLock(lock_path),
        pytest.raises(WorkerAlreadyRunning),
        WorkerLock(lock_path),
    ):
        pass
    print(
        f"Parser boundaries and exclusive worker lock: {time.perf_counter() - started:.3f}s"
    )


def test_default_upload_size_boundary(tmp_path: Path) -> None:
    settings = Settings(data_root=tmp_path / "state")
    settings.data_root.mkdir()
    settings.bootstrap_secret_path.write_text(
        "synthetic-capacity-example-123456789", encoding="utf-8"
    )
    upgrade_database(settings.database_path)
    started = time.perf_counter()
    with TestClient(create_app(settings)) as client:
        origin = {"Origin": settings.allowed_origin}
        login = client.post(
            "/api/v1/session",
            headers=origin,
            json={"bootstrap_secret": "synthetic-capacity-example-123456789"},
        )
        assert login.status_code == 204
        headers = origin | {"X-LakeGuard-CSRF": login.headers["x-lakeguard-csrf"]}
        dataset = client.post(
            "/api/v1/datasets",
            headers=headers | {"Idempotency-Key": "capacity-dataset"},
            json={
                "name": "capacity",
                "contract": {
                    "fields": [
                        {"name": "id", "type": "string"},
                        {"name": "value", "type": "string"},
                    ]
                },
            },
        ).json()["dataset_id"]
        limit = settings.max_upload_bytes
        header = b"id,value\n"
        width, extra = divmod(limit - len(header) - 256 * 3, 256)
        raw = header + b"".join(
            b"1," + b"x" * (width + (index < extra)) + b"\n" for index in range(256)
        )
        assert len(raw) == limit
        accepted = client.post(
            f"/api/v1/datasets/{dataset}/uploads",
            headers=headers | {"Idempotency-Key": "capacity-upload"},
            files={"file": ("capacity.csv", raw, "text/csv")},
        )
        assert accepted.status_code == 201
        assert accepted.json()["bytes"] == limit
        rejected = client.post(
            f"/api/v1/datasets/{dataset}/uploads",
            headers=headers | {"Idempotency-Key": "capacity-over"},
            files={"file": ("capacity.csv", raw + b"x", "text/csv")},
        )
        assert rejected.status_code == 413
    print(
        f"Upload boundary: {limit} bytes accepted, one byte over rejected; "
        f"{time.perf_counter() - started:.3f}s"
    )
