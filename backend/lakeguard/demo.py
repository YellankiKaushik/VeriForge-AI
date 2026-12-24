from __future__ import annotations

import argparse
import json
import secrets
import sqlite3
import uuid
from contextlib import closing
from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient

from lakeguard.api.app import create_app
from lakeguard.config import REPOSITORY_ROOT, Settings
from lakeguard.jobs.worker import LakeGuardWorker
from lakeguard.lakehouse.catalog import LocalSqlCatalogConfig
from lakeguard.lakehouse.intents import SqlitePublicationIntentRepository
from lakeguard.lakehouse.publisher import IcebergPublisher, table_identifier_for_dataset
from lakeguard.persistence.migrations import upgrade_database


def run_demo(provider: str = "rules", model: str = "", *, data_root: Path | None = None) -> dict:
    root = data_root or REPOSITORY_ROOT / "var" / "demos" / str(uuid.uuid4())
    root.mkdir(parents=True, exist_ok=False)
    settings = replace(
        Settings.from_env(), data_root=root, agent_provider=provider, ollama_model=model
    )
    secret = secrets.token_urlsafe(32)
    settings.bootstrap_secret_path.write_text(secret, encoding="utf-8")
    upgrade_database(settings.database_path)
    app = create_app(settings)
    fixtures = REPOSITORY_ROOT / "tests" / "fixtures"
    origin = settings.allowed_origin
    with closing(sqlite3.connect(settings.database_path, check_same_thread=False)) as connection:
        connection.row_factory = sqlite3.Row
        publisher = IcebergPublisher(
            LocalSqlCatalogConfig(
                "lakeguard", root / "catalog" / "catalog.sqlite", root / "warehouse"
            ),
            SqlitePublicationIntentRepository(connection),
        )
        with TestClient(app) as client:
            login = client.post(
                "/api/v1/session", headers={"Origin": origin}, json={"bootstrap_secret": secret}
            )
            login.raise_for_status()
            headers = {"Origin": origin, "X-CSRF-Token": login.headers["x-csrf-token"]}

            def post(path: str, key: str, **kwargs):
                response = client.post(path, headers=headers | {"Idempotency-Key": key}, **kwargs)
                response.raise_for_status()
                return response.json()

            dataset = post(
                "/api/v1/datasets",
                "demo-dataset",
                json={
                    "name": "Synthetic sales",
                    "contract": json.loads(
                        (fixtures / "sales_contract.json").read_text(encoding="utf-8")
                    ),
                },
            )
            dataset_id = dataset["dataset_id"]
            worker = LakeGuardWorker(settings, app.state.session_factory, publisher=publisher)
            runs = []
            for version in (1, 2):
                upload = post(
                    f"/api/v1/datasets/{dataset_id}/uploads",
                    f"demo-upload-{version}",
                    files={
                        "file": (
                            f"sales-v{version}.csv",
                            (fixtures / f"sales_v{version}.csv").read_bytes(),
                            "text/csv",
                        )
                    },
                )
                run = post(
                    f"/api/v1/datasets/{dataset_id}/runs",
                    f"demo-run-{version}",
                    json={"upload_id": upload["upload_id"], "contract_version": 1},
                )
                if not worker.run_once():
                    raise RuntimeError("queued job was not processed")
                if version == 1:
                    proposals = client.get("/api/v1/approvals", headers=headers).json()["items"]
                    proposal = next(item for item in proposals if item["run_id"] == run["run_id"])
                    decision = {
                        "decision": "approve",
                        "revision": proposal["revision"],
                        "proposal_hash": proposal["proposal_hash"],
                        "reason": "Synthetic demo review",
                    }
                    path = f"/api/v1/approvals/{proposal['approval_id']}/decision"
                    invalid_operations = [dict(item) for item in proposal["operations"]]
                    invalid_operations[0]["rule_id"] = "field:unknown:required"
                    invalid = client.post(
                        path,
                        headers=headers | {"Idempotency-Key": "demo-invalid-edit"},
                        json=decision | {"decision": "edit", "operations": invalid_operations},
                    )
                    if invalid.status_code != 422:
                        raise RuntimeError("invalid remediation was not rejected")
                    post(path, "demo-approval", json=decision)
                    post(path, "demo-approval", json=decision)
                    worker = LakeGuardWorker(
                        settings, app.state.session_factory, publisher=publisher
                    )
                    if not worker.run_once():
                        raise RuntimeError("approval resume was not processed")
                detail = client.get(f"/api/v1/runs/{run['run_id']}", headers=headers).json()
                if detail["status"] != "SUCCEEDED":
                    raise RuntimeError(
                        f"run did not succeed: {detail['status']} {detail.get('error_code')}"
                    )
                report = client.get(f"/api/v1/runs/{run['run_id']}/report", headers=headers).json()
                runs.append(
                    {
                        "run_id": run["run_id"],
                        "counts": detail["counts"],
                        "mode": detail["mode"],
                        "verification": report["verification"],
                        "agent_records": report["agents"]["agent_records"],
                    }
                )
            table_id = table_identifier_for_dataset(dataset_id, "lakeguard")
            history = publisher.snapshot_history(table_id)
            first_id = runs[0]["verification"]["snapshot_id"]
            first = publisher.scan_snapshot(table_id, first_id)
            current = next(item for item in history if item["is_current"])
            latest = publisher.scan_snapshot(table_id, current["snapshot_id"])
            result = {
                "data_root": str(root),
                "dataset_id": dataset_id,
                "runs": runs,
                "snapshot_history": list(history),
                "historical_rows": first.num_rows,
                "current_rows": latest.num_rows,
                "historical_amount_sum": str(sum(row["amount"] for row in first.to_pylist())),
                "current_amount_sum": str(sum(row["amount"] for row in latest.to_pylist())),
                "approval_replayed": True,
                "invalid_remediation_rejected": True,
                "worker_recreated_before_resume": True,
            }
    (root / "demo-report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=("rules", "ollama"), default="rules")
    parser.add_argument("--model", default="")
    args = parser.parse_args()
    print(json.dumps(run_demo(args.provider, args.model), indent=2))
