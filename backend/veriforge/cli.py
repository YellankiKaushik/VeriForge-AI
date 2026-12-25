from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import sqlite3
import sys
import uuid
from pathlib import Path

from veriforge.config import get_setting
from veriforge.domain.contracts import DatasetContract
from veriforge.ingestion.parser import IngestionError
from veriforge.ingestion.storage import store_raw_bytes, write_artifact
from veriforge.persistence.backup import BackupError, create_backup, restore_backup
from veriforge.persistence.migrations import upgrade_database
from veriforge.quality.engine import QualityError, run_quality_pipeline
from veriforge.quality.export import candidate_csv_bytes

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_ROOT = REPOSITORY_ROOT / "var"


def _data_root(value: str | None) -> Path:
    configured = value or get_setting("VERIFORGE_DATA_DIR")
    if not configured:
        return DEFAULT_DATA_ROOT.resolve()
    path = Path(configured).expanduser()
    if not path.is_absolute():
        path = REPOSITORY_ROOT / path
    return path.resolve()


def _sales_contract(path: Path) -> DatasetContract:
    return DatasetContract.model_validate_json(path.read_bytes())


def _run_pipeline(raw: bytes, source_format: str, contract: DatasetContract, root: Path) -> dict:
    raw_path, raw_hash = store_raw_bytes(root, raw, source_format)
    report, candidate = run_quality_pipeline(raw, source_format, contract)
    if report.input_sha256 != raw_hash:
        raise RuntimeError("stored source hash does not match pipeline input hash")
    run_id = str(uuid.uuid4())
    output_path = write_artifact(
        root,
        Path("artifacts") / "runs" / run_id / "candidate.csv",
        candidate_csv_bytes(contract, candidate),
    )
    manifest = {
        "run_id": run_id,
        "raw_path": raw_path,
        "raw_bytes": len(raw),
        "raw_sha256": raw_hash,
        "artifact_path": output_path,
        "artifact_bytes": len(candidate_csv_bytes(contract, candidate)),
        "artifact_sha256": hashlib.sha256(candidate_csv_bytes(contract, candidate)).hexdigest(),
        "schema_version": contract.version,
        "candidate_hash": report.candidate_hash,
        "status": report.status,
    }
    write_artifact(
        root,
        Path("artifacts") / "runs" / run_id / "report.json",
        json.dumps(
            {"report": report.model_dump(mode="json"), "manifest": manifest},
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ).encode("utf-8"),
    )
    return {"report": report.model_dump(mode="json"), "manifest": manifest}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m veriforge.cli", description="Local VeriForge AI operations"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    init = subparsers.add_parser("init", help="create local state and a bootstrap secret")
    init.add_argument("--data-dir", default=None)
    migrate = subparsers.add_parser("migrate", help="apply local SQLite schema migrations")
    migrate.add_argument("--data-dir", default=None)
    doctor = subparsers.add_parser("doctor", help="check local runtime dependencies")
    doctor.add_argument("--data-dir", default=None)
    backup = subparsers.add_parser("backup", help="create a verified local state backup")
    backup.add_argument("--data-dir", default=None)
    backup.add_argument("--output", required=True)
    restore = subparsers.add_parser("restore", help="restore a verified backup without overwriting")
    restore.add_argument("--data-dir", default=None)
    restore.add_argument("--source", required=True)
    restore.add_argument("--target", required=True)
    demo = subparsers.add_parser("demo", help="run the deterministic synthetic sales fixture")
    demo.add_argument("--data-dir", default=None)
    run = subparsers.add_parser("run", help="run a local CSV or JSON file through quality checks")
    run.add_argument("--input", required=True)
    run.add_argument("--format", choices=["csv", "json"], required=True)
    run.add_argument("--contract", required=True)
    run.add_argument("--data-dir", default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    root = _data_root(args.data_dir)
    try:
        if args.command == "init":
            root.mkdir(parents=True, exist_ok=True)
            upgrade_database(root / "operational.sqlite")
            secret_path = root / "bootstrap.secret"
            if secret_path.exists():
                print(json.dumps({"status": "ready", "migrations": "current"}))
                return 0
            try:
                with secret_path.open("x", encoding="utf-8") as stream:
                    stream.write(secrets.token_urlsafe(32))
            except FileExistsError:
                print(json.dumps({"status": "ready", "migrations": "current"}))
                return 0
            os.chmod(secret_path, 0o600)
            print(json.dumps({"status": "initialized", "migrations": "current"}))
            return 0
        if args.command == "migrate":
            upgrade_database(root / "operational.sqlite")
            print(json.dumps({"status": "migrated"}))
            return 0
        if args.command == "doctor":
            root.mkdir(parents=True, exist_ok=True)
            import duckdb
            import pyarrow
            import pyiceberg

            print(
                json.dumps(
                    {
                        "status": "ready",
                        "python": sys.version.split()[0],
                        "duckdb": duckdb.__version__,
                        "pyarrow": pyarrow.__version__,
                        "pyiceberg": pyiceberg.__version__,
                        "data_root": str(root),
                    },
                    indent=2,
                )
            )
            return 0
        if args.command == "backup":
            result = create_backup(
                root,
                Path(args.output),
                api_port=int(get_setting("VERIFORGE_API_PORT", "8000")),
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.command == "restore":
            result = restore_backup(Path(args.source), Path(args.target))
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.command == "demo":
            input_path = REPOSITORY_ROOT / "tests" / "fixtures" / "sales_v1.csv"
            contract_path = REPOSITORY_ROOT / "tests" / "fixtures" / "sales_contract.json"
            result = _run_pipeline(
                input_path.read_bytes(), "csv", _sales_contract(contract_path), root
            )
        else:
            input_path = Path(args.input).expanduser().resolve(strict=True)
            contract_path = Path(args.contract).expanduser().resolve(strict=True)
            result = _run_pipeline(
                input_path.read_bytes(), args.format, _sales_contract(contract_path), root
            )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (BackupError, IngestionError, QualityError, OSError, sqlite3.Error, ValueError) as exc:
        code = getattr(exc, "code", "OPERATION_FAILED")
        print(json.dumps({"status": "FAILED", "code": code, "message": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
