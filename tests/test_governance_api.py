from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient
from lakeguard.api.app import create_app
from lakeguard.config import Settings
from lakeguard.jobs.worker import LakeGuardWorker
from lakeguard.lakehouse.catalog import LocalSqlCatalogConfig
from lakeguard.lakehouse.intents import SqlitePublicationIntentRepository
from lakeguard.lakehouse.publisher import IcebergPublisher, table_identifier_for_dataset
from lakeguard.persistence.migrations import upgrade_database
from lakeguard.persistence.models import (
    Approval,
    Job,
    Proposal,
    Publication,
    ResumeIntent,
    Run,
    RunEvent,
)
from sqlalchemy import select

FIXTURES = Path(__file__).parent / "fixtures"
ORIGIN = "http://127.0.0.1:3000"


def _waiting_run(
    tmp_path: Path, source: bytes | None = None
) -> tuple[TestClient, Settings, str, str, str]:
    settings = Settings(data_root=tmp_path / "state", allowed_origin=ORIGIN)
    settings.data_root.mkdir(parents=True)
    settings.bootstrap_secret_path.write_text(
        "synthetic-governance-test-bootstrap-secret", encoding="utf-8"
    )
    app = create_app(settings)
    upgrade_database(settings.database_path)
    client = TestClient(app)
    login = client.post(
        "/api/v1/session",
        headers={"Origin": ORIGIN},
        json={"bootstrap_secret": "synthetic-governance-test-bootstrap-secret"},
    )
    assert login.status_code == 204
    csrf = login.headers["x-csrf-token"]
    headers = {"Origin": ORIGIN, "X-CSRF-Token": csrf}
    created = client.post(
        "/api/v1/datasets",
        headers=headers | {"Idempotency-Key": "dataset"},
        json={
            "name": "sales",
            "contract": json.loads(
                (FIXTURES / "sales_contract.json").read_text(encoding="utf-8")
            ),
        },
    )
    assert created.status_code == 201
    dataset_id = created.json()["dataset_id"]
    upload = client.post(
        f"/api/v1/datasets/{dataset_id}/uploads",
        headers=headers | {"Idempotency-Key": "upload"},
        files={
            "file": (
                "sales.csv",
                source
                if source is not None
                else (FIXTURES / "sales_v1.csv").read_bytes(),
                "text/csv",
            )
        },
    )
    assert upload.status_code == 201
    queued = client.post(
        f"/api/v1/datasets/{dataset_id}/runs",
        headers=headers | {"Idempotency-Key": "run"},
        json={"upload_id": upload.json()["upload_id"], "contract_version": 1},
    )
    assert queued.status_code == 202
    run_id = queued.json()["run_id"]
    worker = LakeGuardWorker(
        settings, app.state.session_factory, worker_id="governance-test"
    )
    assert worker.run_once()
    with app.state.session_factory() as db:
        proposal = db.scalar(select(Proposal).where(Proposal.run_id == run_id))
        assert proposal is not None
        proposal_id = proposal.id
    return client, settings, csrf, run_id, proposal_id


def _decision(
    client: TestClient,
    csrf: str,
    proposal_id: str,
    proposal_hash: str,
    decision: str,
    *,
    key: str,
    operations: list[dict[str, object]] | None = None,
    revision: int = 1,
):
    return client.post(
        f"/api/v1/approvals/{proposal_id}/decision",
        headers={
            "Origin": ORIGIN,
            "X-CSRF-Token": csrf,
            "Idempotency-Key": key,
        },
        json={
            "decision": decision,
            "revision": revision,
            "proposal_hash": proposal_hash,
            "reason": "Reviewed the deterministic row evidence.",
            **({"operations": operations} if operations is not None else {}),
        },
    )


def test_approval_is_durable_idempotent_and_worker_materializes_quarantine(
    tmp_path: Path,
) -> None:
    client, settings, csrf, run_id, proposal_id = _waiting_run(tmp_path)
    try:
        listed = client.get(
            "/api/v1/approvals?status=PENDING&limit=100", headers={"Origin": ORIGIN}
        )
        assert listed.status_code == 200
        item = listed.json()["items"][0]
        assert item["approval_id"] == proposal_id
        assert item["preview"] == {
            "affected_rows": 1,
            "before_rows": 10,
            "after_rows": 7,
        }

        response = _decision(
            client,
            csrf,
            proposal_id,
            item["proposal_hash"],
            "approve",
            key="decision-approve",
        )
        assert response.status_code == 202, response.text
        replay = _decision(
            client,
            csrf,
            proposal_id,
            item["proposal_hash"],
            "approve",
            key="decision-approve",
        )
        assert replay.status_code == 202
        assert replay.json() == response.json()

        with client.app.state.session_factory() as db:
            run = db.get(Run, run_id)
            approval = db.scalar(
                select(Approval).where(Approval.proposal_id == proposal_id)
            )
            intent = db.scalar(
                select(ResumeIntent).where(ResumeIntent.run_id == run_id)
            )
            job = db.scalar(
                select(Job).where(Job.run_id == run_id, Job.kind == "APPROVAL_RESUME")
            )
            assert run is not None and run.status == "QUEUED"
            assert approval is not None and approval.decision == "APPROVE"
            assert intent is not None and intent.state == "PENDING"
            assert job is not None and job.state == "QUEUED"

        worker = LakeGuardWorker(
            settings, client.app.state.session_factory, worker_id="resume-test"
        )
        assert worker.run_once()
        with client.app.state.session_factory() as db:
            run = db.get(Run, run_id)
            intent = db.scalar(
                select(ResumeIntent).where(ResumeIntent.run_id == run_id)
            )
            assert run is not None and run.status == "FAILED"
            assert run.error_code == "PUBLISHER_UNAVAILABLE"
            assert intent is not None and intent.state == "RECOVERY_REQUIRED"
            counts = json.loads(run.counts_json or "{}")
            assert counts["quarantined_rows"] == 1
            report_bundle = json.loads(run.report_json or "{}")
            report = report_bundle["report"]
            assert report["pending_review_rows"] == 0
            assert report["dispositions"][7]["disposition"] == "QUARANTINED"
            quarantine = (
                settings.data_root / report_bundle["manifest"]["quarantine_path"]
            )
            assert quarantine.is_file()
            assert len(quarantine.read_text(encoding="utf-8").splitlines()) == 2
    finally:
        client.close()


def test_edit_creates_new_pending_revision_and_stale_hash_is_rejected(
    tmp_path: Path,
) -> None:
    client, _settings, csrf, _run_id, proposal_id = _waiting_run(tmp_path)
    try:
        item = client.get(
            "/api/v1/approvals?status=PENDING", headers={"Origin": ORIGIN}
        ).json()["items"][0]
        stale = _decision(
            client,
            csrf,
            proposal_id,
            "0" * 64,
            "reject",
            key="stale-hash",
        )
        assert stale.status_code == 409

        operations = item["operations"]
        operations[0]["op_id"] = "operator-reviewed-operation"
        edited = _decision(
            client,
            csrf,
            proposal_id,
            item["proposal_hash"],
            "edit",
            key="decision-edit",
            operations=operations,
        )
        assert edited.status_code == 202, edited.text
        assert edited.json()["status"] == "PENDING"
        current = client.get(
            "/api/v1/approvals?status=PENDING", headers={"Origin": ORIGIN}
        ).json()["items"]
        assert len(current) == 1
        assert current[0]["revision"] == 2
        assert current[0]["operations"][0]["op_id"] == "operator-reviewed-operation"
        with client.app.state.session_factory() as db:
            old = db.get(Proposal, proposal_id)
            edit_approval = db.scalar(
                select(Approval).where(Approval.proposal_id == proposal_id)
            )
            assert old is not None and old.status == "SUPERSEDED"
            assert edit_approval is not None and edit_approval.decision == "EDIT"
    finally:
        client.close()


def test_rejection_is_terminal_and_never_queues_publication(tmp_path: Path) -> None:
    client, _settings, csrf, run_id, proposal_id = _waiting_run(tmp_path)
    try:
        item = client.get(
            "/api/v1/approvals?status=PENDING", headers={"Origin": ORIGIN}
        ).json()["items"][0]
        response = _decision(
            client,
            csrf,
            proposal_id,
            item["proposal_hash"],
            "reject",
            key="decision-reject",
        )
        assert response.status_code == 202
        with client.app.state.session_factory() as db:
            run = db.get(Run, run_id)
            resume = db.scalar(
                select(Job).where(Job.run_id == run_id, Job.kind == "APPROVAL_RESUME")
            )
            assert run is not None and run.status == "REJECTED"
            assert resume is None
    finally:
        client.close()


def test_competing_decisions_record_only_one_outcome(tmp_path: Path) -> None:
    client, _settings, csrf, run_id, proposal_id = _waiting_run(tmp_path)
    try:
        proposal = client.get("/api/v1/approvals", headers={"Origin": ORIGIN}).json()[
            "items"
        ][0]

        def decide(decision: str):
            return _decision(
                client,
                csrf,
                proposal_id,
                proposal["proposal_hash"],
                decision,
                key=f"competing-{decision}",
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(decide, ("approve", "reject")))
        assert sorted(response.status_code for response in responses) == [202, 409]
        with client.app.state.session_factory() as db:
            approvals = list(
                db.scalars(select(Approval).where(Approval.proposal_id == proposal_id))
            )
            assert len(approvals) == 1
            run = db.get(Run, run_id)
            assert run is not None
            assert run.status == (
                "QUEUED" if approvals[0].decision == "APPROVE" else "REJECTED"
            )
    finally:
        client.close()


def test_multiple_violations_on_one_row_have_one_approval_disposition(
    tmp_path: Path,
) -> None:
    source = (FIXTURES / "sales_v1.csv").read_bytes().replace(b"8,,80", b"8,,bad")
    assert source != (FIXTURES / "sales_v1.csv").read_bytes()
    client, _settings, csrf, _run_id, proposal_id = _waiting_run(tmp_path, source)
    try:
        item = client.get(
            "/api/v1/approvals?status=PENDING", headers={"Origin": ORIGIN}
        ).json()["items"][0]
        ordinals = [
            ordinal
            for operation in item["operations"]
            for ordinal in operation["row_ordinals"]
        ]
        assert len(ordinals) == len(set(ordinals)) == 1
        response = _decision(
            client,
            csrf,
            proposal_id,
            item["proposal_hash"],
            "approve",
            key="multi-approve",
        )
        assert response.status_code == 202, response.text
    finally:
        client.close()


def test_expired_proposal_cannot_resume(tmp_path: Path) -> None:
    client, _settings, csrf, run_id, proposal_id = _waiting_run(tmp_path)
    try:
        item = client.get(
            "/api/v1/approvals?status=PENDING", headers={"Origin": ORIGIN}
        ).json()["items"][0]
        with client.app.state.session_factory() as db:
            db.get(Proposal, proposal_id).expires_at = "2000-01-01T00:00:00.000000Z"
            db.commit()
        response = _decision(
            client,
            csrf,
            proposal_id,
            item["proposal_hash"],
            "approve",
            key="expired-approve",
        )
        assert response.status_code == 409
        with client.app.state.session_factory() as db:
            assert (
                db.scalar(
                    select(Job).where(
                        Job.run_id == run_id, Job.kind == "APPROVAL_RESUME"
                    )
                )
                is None
            )
    finally:
        client.close()


def test_approved_run_resumes_and_publishes_in_new_worker_process(
    tmp_path: Path,
) -> None:
    client, settings, csrf, run_id, proposal_id = _waiting_run(tmp_path)
    try:
        item = client.get(
            "/api/v1/approvals?status=PENDING", headers={"Origin": ORIGIN}
        ).json()["items"][0]
        decision = _decision(
            client,
            csrf,
            proposal_id,
            item["proposal_hash"],
            "approve",
            key="process-resume-approve",
        )
        assert decision.status_code == 202, decision.text

        script = r"""
import sqlite3
import sys
from pathlib import Path
from lakeguard.config import Settings
from lakeguard.jobs.worker import LakeGuardWorker
from lakeguard.lakehouse.catalog import LocalSqlCatalogConfig
from lakeguard.lakehouse.intents import SqlitePublicationIntentRepository
from lakeguard.lakehouse.publisher import IcebergPublisher
from lakeguard.persistence.db import make_engine, make_session_factory
root = Path(sys.argv[1])
settings = Settings(data_root=root)
engine = make_engine(settings.database_path)
connection = sqlite3.connect(settings.database_path, timeout=5, check_same_thread=False)
connection.row_factory = sqlite3.Row
connection.execute("PRAGMA foreign_keys = ON")
connection.execute("PRAGMA busy_timeout = 5000")
publisher = IcebergPublisher(LocalSqlCatalogConfig(
    "lakeguard", root / "catalog" / "catalog.sqlite", root / "warehouse"),
    SqlitePublicationIntentRepository(connection))
worker = LakeGuardWorker(
    settings, make_session_factory(engine), worker_id="process-resume", publisher=publisher
)
if not worker.run_once():
    raise SystemExit("approved resume job was not claimed")
connection.close()
engine.dispose()
"""
        completed = subprocess.run(
            [sys.executable, "-c", script, str(settings.data_root)],
            cwd=Path(__file__).resolve().parents[1] / "backend",
            capture_output=True,
            text=True,
            timeout=90,
            check=False,
        )
        assert completed.returncode == 0, completed.stdout + completed.stderr
        with client.app.state.session_factory() as db:
            run = db.get(Run, run_id)
            job = db.scalar(
                select(Job).where(Job.run_id == run_id, Job.kind == "APPROVAL_RESUME")
            )
            publication = db.scalar(
                select(Publication).where(Publication.run_id == run_id)
            )
            intent = db.scalar(
                select(ResumeIntent).where(ResumeIntent.run_id == run_id)
            )
            assert run is not None and run.status == "SUCCEEDED"
            assert job is not None and job.state == "DONE"
            assert publication is not None and publication.state == "COMMITTED"
            assert intent is not None and intent.state == "DONE"
            snapshot_id = publication.snapshot_id
            dataset_id = run.dataset_id
        connection = sqlite3.connect(
            settings.database_path, timeout=5, check_same_thread=False
        )
        connection.row_factory = sqlite3.Row
        publisher = IcebergPublisher(
            LocalSqlCatalogConfig(
                "lakeguard",
                settings.data_root / "catalog" / "catalog.sqlite",
                settings.data_root / "warehouse",
            ),
            SqlitePublicationIntentRepository(connection),
        )
        table_id = table_identifier_for_dataset(dataset_id, "lakeguard")
        historical = publisher.scan_snapshot(table_id, snapshot_id)
        assert historical.num_rows == 7
        assert sum(row["amount"] for row in historical.to_pylist()) == 280
        connection.close()
    finally:
        client.close()


def test_approved_fixture_publishes_real_iceberg_history_and_replaces_v1(
    tmp_path: Path,
) -> None:
    client, settings, csrf, run_id, proposal_id = _waiting_run(tmp_path)
    connection = sqlite3.connect(
        settings.database_path, timeout=5, check_same_thread=False
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")
    publisher = IcebergPublisher(
        LocalSqlCatalogConfig(
            catalog_name="lakeguard",
            catalog_database=settings.data_root / "catalog" / "catalog.sqlite",
            warehouse=settings.data_root / "warehouse",
        ),
        SqlitePublicationIntentRepository(connection),
    )
    try:
        proposal = client.get(
            "/api/v1/approvals?status=PENDING", headers={"Origin": ORIGIN}
        ).json()["items"][0]
        approved = _decision(
            client,
            csrf,
            proposal_id,
            proposal["proposal_hash"],
            "approve",
            key="integrated-approve",
        )
        assert approved.status_code == 202
        worker = LakeGuardWorker(
            settings,
            client.app.state.session_factory,
            worker_id="iceberg-integration",
            publisher=publisher,
        )
        assert worker.run_once()
        with client.app.state.session_factory() as db:
            first_run = db.get(Run, run_id)
            first_publication = db.scalar(
                select(Publication).where(Publication.run_id == run_id)
            )
            failure_event = db.scalar(
                select(RunEvent)
                .where(
                    RunEvent.run_id == run_id,
                    RunEvent.event_type == "RECOVERY_REQUIRED",
                )
                .order_by(RunEvent.seq.desc())
                .limit(1)
            )
            assert first_run is not None and first_run.status == "SUCCEEDED", (
                first_run.status if first_run else None,
                first_run.error_code if first_run else None,
                first_publication.recovery_reason if first_publication else None,
                json.loads(failure_event.payload_json) if failure_event else None,
            )
            assert (
                first_publication is not None and first_publication.state == "COMMITTED"
            )
            assert first_publication.snapshot_id is not None
            first_snapshot_id = first_publication.snapshot_id
            dataset_id = first_run.dataset_id
        table_identifier = table_identifier_for_dataset(dataset_id, "lakeguard")
        first_history = publisher.snapshot_history(table_identifier)
        assert len(first_history) == 1
        assert first_history[0]["snapshot_id"] == first_snapshot_id
        first_scan = publisher.scan_snapshot(table_identifier, first_snapshot_id)
        assert first_scan.num_rows == 7
        assert sum(row["amount"] for row in first_scan.to_pylist()) == 280

        upload = client.post(
            f"/api/v1/datasets/{dataset_id}/uploads",
            headers={
                "Origin": ORIGIN,
                "X-CSRF-Token": csrf,
                "Idempotency-Key": "integrated-upload-v2",
            },
            files={
                "file": (
                    "sales-v2.csv",
                    (FIXTURES / "sales_v2.csv").read_bytes(),
                    "text/csv",
                )
            },
        )
        assert upload.status_code == 201
        next_run = client.post(
            f"/api/v1/datasets/{dataset_id}/runs",
            headers={
                "Origin": ORIGIN,
                "X-CSRF-Token": csrf,
                "Idempotency-Key": "integrated-run-v2",
            },
            json={"upload_id": upload.json()["upload_id"], "contract_version": 1},
        )
        assert next_run.status_code == 202
        assert worker.run_once()
        with client.app.state.session_factory() as db:
            second_run = db.get(Run, next_run.json()["run_id"])
            assert second_run is not None and second_run.status == "SUCCEEDED"
        history = publisher.snapshot_history(table_identifier)
        assert len(history) >= 3
        current = [item for item in history if item["is_current"]]
        assert len(current) == 1
        assert current[0]["row_count"] == 8
        current_scan = publisher.scan_snapshot(
            table_identifier, current[0]["snapshot_id"]
        )
        assert sum(row["amount"] for row in current_scan.to_pylist()) == 370
        preserved_first = publisher.scan_snapshot(table_identifier, first_snapshot_id)
        assert preserved_first.num_rows == 7
        assert sum(row["amount"] for row in preserved_first.to_pylist()) == 280
        headers = {"Origin": ORIGIN}
        snapshots = client.get(
            f"/api/v1/datasets/{dataset_id}/snapshots", headers=headers
        )
        assert snapshots.status_code == 200
        assert snapshots.json()["items"][0]["snapshot_id"] == current[0]["snapshot_id"]
        comparison = client.get(
            f"/api/v1/datasets/{dataset_id}/compare",
            params={
                "from_snapshot": first_snapshot_id,
                "to_snapshot": current[0]["snapshot_id"],
            },
            headers=headers,
        )
        assert comparison.json() == {
            "from_rows": 7,
            "to_rows": 8,
            "delta": 1,
            "comparison_mode": "row_count",
        }
        exported = client.get(
            f"/api/v1/datasets/{dataset_id}/export",
            params={"snapshot_id": first_snapshot_id},
            headers=headers,
        )
        assert exported.status_code == 200
        assert exported.headers["content-disposition"] == (
            f'attachment; filename="veriforge-{dataset_id}-{first_snapshot_id}.csv"'
        )
        assert len(exported.text.splitlines()) == 8
        report = client.get(f"/api/v1/runs/{run_id}/report", headers=headers)
        assert report.status_code == 200
        assert report.json()["verification"]["status"] == "VERIFIED"
        assert report.json()["verification"]["evidence"]["numeric_aggregates"][
            "amount"
        ] == {
            "non_null_count": 7,
            "min": "10.00",
            "max": "70.00",
            "sum": "280.00",
        }
        assert report.json()["agents"]["mode"] == "rules"
        assert {
            record["role"] for record in report.json()["agents"]["agent_records"]
        } == {
            "investigator",
            "remediator",
            "reporter",
        }
        assert client.get("/api/v1/runs", headers=headers).json()["items"]
        assert client.get("/api/v1/audit", headers=headers).json()["items"]
        detail = client.get(f"/api/v1/datasets/{dataset_id}", headers=headers)
        assert detail.json()["contract"]["fields"]
    finally:
        connection.close()
        client.close()
