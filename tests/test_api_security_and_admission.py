from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from lakeguard.api.app import create_app
from lakeguard.config import Settings
from lakeguard.persistence.migrations import upgrade_database
from lakeguard.persistence.models import AuditEvent, Contract, Dataset, Job, Run, Upload
from sqlalchemy import select

FIXTURES = Path(__file__).parent / "fixtures"
ALLOWED_ORIGIN = "http://127.0.0.1:3000"


@pytest.fixture
def client(tmp_path: Path):
    settings = Settings(data_root=tmp_path / "state", allowed_origin=ALLOWED_ORIGIN)
    settings.data_root.mkdir(parents=True)
    settings.bootstrap_secret_path.write_text(
        "synthetic-test-bootstrap-secret-not-real", encoding="utf-8"
    )
    app = create_app(settings)
    upgrade_database(settings.database_path)
    with TestClient(app) as test_client:
        yield test_client


def login(client: TestClient, origin: str = ALLOWED_ORIGIN) -> str:
    response = client.post(
        "/api/v1/session",
        headers={"Origin": origin},
        json={"bootstrap_secret": "synthetic-test-bootstrap-secret-not-real"},
    )
    assert response.status_code == 204
    assert response.cookies
    assert response.headers["x-lakeguard-csrf"]
    cookie = next(iter(response.cookies.jar))
    assert cookie.has_nonstandard_attr("HttpOnly")
    assert cookie.get_nonstandard_attr("SameSite") == "strict"
    return response.headers["x-lakeguard-csrf"]


def auth_headers(csrf: str, *, key: str | None = None) -> dict[str, str]:
    headers = {"Origin": ALLOWED_ORIGIN, "X-LakeGuard-CSRF": csrf}
    if key:
        headers["Idempotency-Key"] = key
    return headers


def create_sales_dataset(
    client: TestClient, csrf: str, key: str = "dataset-key-1"
) -> dict:
    return client.post(
        "/api/v1/datasets",
        headers=auth_headers(csrf, key=key),
        json={
            "name": "sales",
            "contract": json.loads(
                (FIXTURES / "sales_contract.json").read_text(encoding="utf-8")
            ),
        },
    )


def test_health_and_authentication_boundary(client: TestClient) -> None:
    assert client.get("/health/live").status_code == 200
    not_ready = client.get("/health/ready")
    assert not_ready.status_code == 503
    assert not_ready.json()["dependencies"]["operational_db"] == "ready"
    assert not_ready.json()["dependencies"]["worker"] == "unavailable"
    assert client.get("/api/v1/datasets").status_code == 401
    assert (
        client.post(
            "/api/v1/session",
            headers={"Origin": "http://localhost:3000"},
            json={"bootstrap_secret": "synthetic-test-bootstrap-secret-not-real"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/session",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"bootstrap_secret": "wrong-bootstrap-secret-value-long-enough"},
        ).status_code
        == 401
    )


def test_dataset_create_idempotency_and_name_conflict(client: TestClient) -> None:
    csrf = login(client)
    first = create_sales_dataset(client, csrf)
    replay = create_sales_dataset(client, csrf)
    assert first.status_code == 201
    assert replay.status_code == 201
    assert replay.json() == first.json()

    conflicting_payload = client.post(
        "/api/v1/datasets",
        headers=auth_headers(csrf, key="dataset-key-1"),
        json={
            "name": "other-name",
            "contract": json.loads(
                (FIXTURES / "sales_contract.json").read_text(encoding="utf-8")
            ),
        },
    )
    assert conflicting_payload.status_code == 409
    duplicate_name = create_sales_dataset(client, csrf, key="dataset-key-2")
    assert duplicate_name.status_code == 409
    assert client.get("/api/v1/datasets").json()["items"][0]["name"] == "sales"


def test_upload_validates_bytes_hashes_content_and_ignores_client_path(
    client: TestClient, tmp_path: Path
) -> None:
    csrf = login(client)
    dataset_id = create_sales_dataset(client, csrf).json()["dataset_id"]
    raw = (FIXTURES / "sales_v1.csv").read_bytes()
    response = client.post(
        f"/api/v1/datasets/{dataset_id}/uploads",
        headers=auth_headers(csrf, key="upload-key-1"),
        files={"file": ("../../orders.csv", raw, "text/csv")},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["bytes"] == len(raw)
    assert (
        body["sha256"]
        == "2b03ae0adb3124150b87aca078561c2c3ae9993f01f57b46bbb8e7b442f7c1c2"
    )
    assert body["format"] == "csv"
    raw_files = list(
        (tmp_path / "state" / "inbox-raw" / dataset_id / "raw").glob("*.csv")
    )
    assert len(raw_files) == 1
    assert raw_files[0].read_bytes() == raw
    assert not (tmp_path / "orders.csv").exists()


def test_invalid_and_oversized_uploads_are_rejected_before_storage(
    tmp_path: Path,
) -> None:
    settings = Settings(
        data_root=tmp_path / "limited",
        max_upload_bytes=64,
        allowed_origin=ALLOWED_ORIGIN,
    )
    settings.data_root.mkdir(parents=True)
    settings.bootstrap_secret_path.write_text(
        "synthetic-test-bootstrap-secret-not-real", encoding="utf-8"
    )
    app = create_app(settings)
    upgrade_database(settings.database_path)
    with TestClient(app) as test_client:
        csrf = login(test_client)
        dataset_id = create_sales_dataset(test_client, csrf).json()["dataset_id"]
        malformed = test_client.post(
            f"/api/v1/datasets/{dataset_id}/uploads",
            headers=auth_headers(csrf, key="bad-upload"),
            files={"file": ("bad.csv", b"a,b\n1\n", "text/csv")},
        )
        large = test_client.post(
            f"/api/v1/datasets/{dataset_id}/uploads",
            headers=auth_headers(csrf, key="large-upload"),
            files={"file": ("large.csv", b"a,b\n" + b"1,2\n" * 40, "text/csv")},
        )
        assert malformed.status_code == 422
        assert large.status_code == 413
        assert not (settings.data_root / "raw").exists()


def test_run_admission_checks_dataset_and_persists_job_and_events(
    client: TestClient,
) -> None:
    csrf = login(client)
    sales_id = create_sales_dataset(client, csrf).json()["dataset_id"]
    customers_contract = json.loads(
        (FIXTURES / "customers_contract.json").read_text(encoding="utf-8")
    )
    customers_id = client.post(
        "/api/v1/datasets",
        headers=auth_headers(csrf, key="customer-dataset-key"),
        json={"name": "customers", "contract": customers_contract},
    ).json()["dataset_id"]
    upload = client.post(
        f"/api/v1/datasets/{sales_id}/uploads",
        headers=auth_headers(csrf, key="upload-for-run"),
        files={
            "file": ("sales.csv", (FIXTURES / "sales_v1.csv").read_bytes(), "text/csv")
        },
    ).json()

    cross_dataset = client.post(
        f"/api/v1/datasets/{customers_id}/runs",
        headers=auth_headers(csrf, key="cross-dataset-run"),
        json={"upload_id": upload["upload_id"], "contract_version": 1},
    )
    assert cross_dataset.status_code == 409
    run_response = client.post(
        f"/api/v1/datasets/{sales_id}/runs",
        headers=auth_headers(csrf, key="run-key-1"),
        json={"upload_id": upload["upload_id"], "contract_version": 1},
    )
    assert run_response.status_code == 202
    run_id = run_response.json()["run_id"]
    assert run_response.json()["status"] == "QUEUED"
    replay = client.post(
        f"/api/v1/datasets/{sales_id}/runs",
        headers=auth_headers(csrf, key="run-key-1"),
        json={"upload_id": upload["upload_id"], "contract_version": 1},
    )
    assert replay.status_code == 202
    assert replay.json() == run_response.json()
    assert client.get(f"/api/v1/runs/{run_id}").json()["status"] == "QUEUED"
    events = client.get(f"/api/v1/runs/{run_id}/events").json()["items"]
    assert events[0]["event_type"] == "RUN_QUEUED"

    factory = client.app.state.session_factory
    with factory() as db:
        assert db.scalar(select(Job).where(Job.run_id == run_id)) is not None
        assert db.scalar(select(Run).where(Run.id == run_id)) is not None
        assert (
            db.scalar(select(Upload).where(Upload.id == upload["upload_id"]))
            is not None
        )
        assert db.scalar(select(Dataset).where(Dataset.id == sales_id)) is not None
        assert (
            db.scalar(select(Contract).where(Contract.dataset_id == sales_id))
            is not None
        )
        assert (
            db.scalar(select(AuditEvent).where(AuditEvent.action == "RUN_ADMITTED"))
            is not None
        )


def test_different_upload_cannot_start_while_dataset_run_is_active(
    client: TestClient,
) -> None:
    csrf = login(client)
    dataset_id = create_sales_dataset(client, csrf).json()["dataset_id"]
    uploads = []
    for version in (1, 2):
        response = client.post(
            f"/api/v1/datasets/{dataset_id}/uploads",
            headers=auth_headers(csrf, key=f"upload-version-{version}"),
            files={
                "file": (
                    f"sales-v{version}.csv",
                    (FIXTURES / f"sales_v{version}.csv").read_bytes(),
                    "text/csv",
                )
            },
        )
        assert response.status_code == 201
        uploads.append(response.json()["upload_id"])
    first = client.post(
        f"/api/v1/datasets/{dataset_id}/runs",
        headers=auth_headers(csrf, key="first-run"),
        json={"upload_id": uploads[0], "contract_version": 1},
    )
    assert first.status_code == 202
    second = client.post(
        f"/api/v1/datasets/{dataset_id}/runs",
        headers=auth_headers(csrf, key="second-run"),
        json={"upload_id": uploads[1], "contract_version": 1},
    )
    assert second.status_code == 409
    with client.app.state.session_factory() as db:
        assert (
            len(db.scalars(select(Run).where(Run.dataset_id == dataset_id)).all()) == 1
        )


def test_csrf_logout_revokes_session(client: TestClient) -> None:
    csrf = login(client)
    denied = client.post("/api/v1/logout", headers={"Origin": ALLOWED_ORIGIN})
    assert denied.status_code == 403
    accepted = client.post(
        "/api/v1/logout", headers={"Origin": ALLOWED_ORIGIN, "X-LakeGuard-CSRF": csrf}
    )
    assert accepted.status_code == 204
    assert client.get("/api/v1/datasets").status_code == 401
