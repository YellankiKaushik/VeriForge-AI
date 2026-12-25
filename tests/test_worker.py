from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select
from veriforge.api.app import create_app
from veriforge.config import Settings
from veriforge.jobs.locking import WorkerLock
from veriforge.jobs.worker import VeriForgeWorker
from veriforge.persistence.migrations import upgrade_database
from veriforge.persistence.models import Job, Proposal, Run

FIXTURES = Path(__file__).parent / "fixtures"
ORIGIN = "http://127.0.0.1:3000"


def _logged_in_client(tmp_path: Path) -> tuple[TestClient, Settings, str]:
    settings = Settings(data_root=tmp_path / "state", allowed_origin=ORIGIN)
    settings.data_root.mkdir(parents=True)
    settings.bootstrap_secret_path.write_text(
        "synthetic-worker-test-bootstrap-secret", encoding="utf-8"
    )
    app = create_app(settings)
    upgrade_database(settings.database_path)
    client = TestClient(app)
    response = client.post(
        "/api/v1/session",
        headers={"Origin": ORIGIN},
        json={"bootstrap_secret": "synthetic-worker-test-bootstrap-secret"},
    )
    assert response.status_code == 204
    return client, settings, response.headers["x-veriforge-csrf"]


def test_worker_processes_sales_fixture_to_durable_approval(tmp_path: Path) -> None:
    client, settings, csrf = _logged_in_client(tmp_path)
    try:
        headers = {
            "Origin": ORIGIN,
            "X-VeriForge-CSRF": csrf,
            "Idempotency-Key": "dataset-1",
        }
        dataset_response = client.post(
            "/api/v1/datasets",
            headers=headers,
            json={
                "name": "sales",
                "contract": json.loads(
                    (FIXTURES / "sales_contract.json").read_text(encoding="utf-8")
                ),
            },
        )
        assert dataset_response.status_code == 201
        dataset_id = dataset_response.json()["dataset_id"]
        upload = client.post(
            f"/api/v1/datasets/{dataset_id}/uploads",
            headers=headers | {"Idempotency-Key": "upload-1"},
            files={
                "file": (
                    "sales.csv",
                    (FIXTURES / "sales_v1.csv").read_bytes(),
                    "text/csv",
                )
            },
        )
        assert upload.status_code == 201
        run_response = client.post(
            f"/api/v1/datasets/{dataset_id}/runs",
            headers=headers | {"Idempotency-Key": "run-1"},
            json={"upload_id": upload.json()["upload_id"], "contract_version": 1},
        )
        assert run_response.status_code == 202
        run_id = run_response.json()["run_id"]

        worker = VeriForgeWorker(
            settings, client.app.state.session_factory, worker_id="test-worker"
        )
        assert worker.run_once() is True

        with client.app.state.session_factory() as db:
            run = db.get(Run, run_id)
            job = db.scalar(select(Job).where(Job.run_id == run_id))
            proposal = db.scalar(select(Proposal).where(Proposal.run_id == run_id))
            assert run is not None and run.status == "WAITING_APPROVAL", (
                run.status if run else None,
                run.error_code if run else None,
            )
            assert run.counts_json is not None
            assert json.loads(run.counts_json) == {
                "candidate_rows": 7,
                "duplicate_rows": 2,
                "pending_review_rows": 1,
                "raw_rows": 10,
                "unique_rows": 8,
            }
            assert job is not None and job.state == "DONE"
            assert proposal is not None and proposal.status == "PENDING"
            assert proposal.input_hash == upload.json()["sha256"]
            assert proposal.candidate_hash == run.candidate_hash
            simulation = json.loads(proposal.simulation_json)
            assert simulation["pending_ordinals"] == [8]
            assert simulation["candidate_rows"] == 7
            report = json.loads(run.report_json)
            candidate_path = settings.data_root / report["manifest"]["candidate_path"]
            assert candidate_path.is_file()
            assert len(candidate_path.read_text(encoding="utf-8").splitlines()) == 8
    finally:
        client.close()


def test_worker_lock_can_be_acquired_and_released(tmp_path: Path) -> None:
    lock = WorkerLock(tmp_path / "locks" / "worker.lock")
    lock.acquire()
    assert (tmp_path / "locks" / "worker.lock").exists()
    lock.release()
    second_lock = WorkerLock(tmp_path / "locks" / "worker.lock")
    second_lock.acquire()
    second_lock.release()
