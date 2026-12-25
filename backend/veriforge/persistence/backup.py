from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import sqlite3
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

from veriforge.config import get_setting
from veriforge.jobs.locking import WorkerAlreadyRunning, WorkerLock
from veriforge.lakehouse.catalog import (
    LocalSqlCatalogConfig,
    catalog_name_for_root,
    dispose_catalog,
    open_local_sql_catalog,
)
from veriforge.lakehouse.publisher import snapshot_property

MANIFEST_NAME = "manifest.json"
BACKUP_FORMAT_VERSION = 1
_SKIP_DIRECTORIES = {"locks", "runtime"}
_SQLITE_SIDECARS = ("-wal", "-shm", "-journal")


class BackupError(RuntimeError):
    """Raised when a backup or restoration cannot be completed safely."""


def _inside(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
    except ValueError:
        return False
    return True


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _integrity_check(path: Path) -> None:
    connection = sqlite3.connect(path, timeout=30)
    try:
        result = connection.execute("PRAGMA integrity_check").fetchone()
        if result is None or result[0] != "ok":
            raise BackupError(f"SQLite integrity check failed for {path.name}")
        violations = connection.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise BackupError(f"SQLite foreign-key check failed for {path.name}")
    finally:
        connection.close()


def _sqlite_backup(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    source_connection = sqlite3.connect(source, timeout=30)
    target_connection = sqlite3.connect(destination, timeout=30)
    try:
        source_connection.execute("PRAGMA query_only=ON")
        source_check = source_connection.execute("PRAGMA integrity_check").fetchone()
        if source_check is None or source_check[0] != "ok":
            raise BackupError(f"source SQLite integrity check failed for {source.name}")
        source_connection.backup(target_connection, pages=512, sleep=0.01)
        target_connection.commit()
    finally:
        target_connection.close()
        source_connection.close()
    _integrity_check(destination)


def _configuration_metadata(data_root: Path, api_port: int) -> dict[str, Any]:
    try:
        watched = json.loads(get_setting("VERIFORGE_WATCHED_FOLDERS", "{}"))
    except json.JSONDecodeError as exc:
        raise BackupError("watched-folder configuration is not valid JSON") from exc
    if not isinstance(watched, dict):
        raise BackupError("watched-folder configuration must be a JSON object")
    return {
        "data_root": str(data_root),
        "bind_host": get_setting("VERIFORGE_BIND_HOST", "127.0.0.1"),
        "api_port": api_port,
        "allowed_origin": get_setting("VERIFORGE_ALLOWED_ORIGIN", "http://127.0.0.1:3000"),
        "agent_provider": get_setting(
            "VERIFORGE_AGENT_PROVIDER", get_setting("VERIFORGE_PROVIDER", "rules")
        ),
        "agent_model": get_setting(
            "VERIFORGE_OLLAMA_MODEL", get_setting("VERIFORGE_LOCAL_API_MODEL", "")
        ),
        "max_upload_bytes": int(get_setting("VERIFORGE_MAX_UPLOAD_BYTES", 25 * 1024 * 1024)),
        "max_rows": 100_000,
        "max_columns": 200,
        "watched_folders": {str(key): str(value) for key, value in sorted(watched.items())},
        "credential_values_in_manifest": False,
    }


def _catalog_inventory(data_root: Path, *, scan_snapshots: bool) -> list[dict[str, Any]]:
    catalog_path = data_root / "catalog" / "catalog.sqlite"
    if not catalog_path.is_file():
        return []
    config = LocalSqlCatalogConfig(
        catalog_name=catalog_name_for_root(data_root),
        catalog_database=catalog_path,
        warehouse=data_root / "warehouse",
    )
    catalog = open_local_sql_catalog(config)
    inventory: list[dict[str, Any]] = []
    try:
        for namespace in catalog.list_namespaces():
            for identifier in catalog.list_tables(namespace):
                table = catalog.load_table(identifier)
                snapshots: list[dict[str, Any]] = []
                for snapshot in table.metadata.snapshots:
                    item: dict[str, Any] = {
                        "snapshot_id": str(snapshot.snapshot_id),
                        "operation": getattr(
                            snapshot.summary.get("operation"),
                            "value",
                            snapshot.summary.get("operation"),
                        ),
                        "operation_id": snapshot_property(snapshot.summary, "operation_id"),
                        "candidate_hash": snapshot_property(snapshot.summary, "candidate_hash"),
                    }
                    if scan_snapshots:
                        arrow_table = table.scan(snapshot_id=snapshot.snapshot_id).to_arrow()
                        item["row_count"] = arrow_table.num_rows
                        item["numeric_sums"] = _numeric_sums(arrow_table)
                    snapshots.append(item)
                inventory.append(
                    {
                        "identifier": list(identifier),
                        "location": str(table.location()),
                        "current_snapshot_id": (
                            str(table.metadata.current_snapshot_id)
                            if table.metadata.current_snapshot_id is not None
                            else None
                        ),
                        "snapshots": snapshots,
                    }
                )
    finally:
        dispose_catalog(catalog)
    return inventory


def _numeric_sums(table: Any) -> dict[str, str]:
    import pyarrow as pa

    sums: dict[str, str] = {}
    for field, column in zip(table.schema, table.columns, strict=True):
        if not (
            pa.types.is_integer(field.type)
            or pa.types.is_floating(field.type)
            or pa.types.is_decimal(field.type)
        ):
            continue
        values = [value for value in column.to_pylist() if value is not None]
        if not values:
            continue
        total = sum(values)
        sums[field.name] = format(total, "f") if hasattr(total, "as_tuple") else str(total)
    return sums


def _iter_state_files(data_root: Path) -> list[tuple[Path, Path]]:
    files: list[tuple[Path, Path]] = []
    for path in sorted(data_root.rglob("*")):
        relative = path.relative_to(data_root)
        if relative == Path("bootstrap.secret"):
            continue
        if any(part in _SKIP_DIRECTORIES for part in relative.parts):
            continue
        if path.is_symlink():
            raise BackupError(f"symbolic links are not supported in the state root: {relative}")
        if not path.is_file() or path.name.endswith(_SQLITE_SIDECARS):
            continue
        files.append((path, relative))
    return files


def _assert_quiescent(data_root: Path, api_port: int) -> WorkerLock:
    services_file = data_root / "runtime" / "dev-services.json"
    if services_file.exists():
        raise BackupError("development services are recorded as running; stop them before backup")
    if api_port > 0:
        try:
            with socket.create_connection(("127.0.0.1", api_port), timeout=0.2):
                raise BackupError("the local API is accepting connections; stop it before backup")
        except ConnectionRefusedError:
            pass
        except OSError as exc:
            if getattr(exc, "winerror", None) != 10061:
                raise BackupError("could not confirm the local API is stopped") from exc
    worker_lock = WorkerLock(data_root / "locks" / "worker.lock")
    try:
        worker_lock.acquire()
    except WorkerAlreadyRunning as exc:
        raise BackupError("a worker owns the data root; stop it before backup") from exc
    return worker_lock


def create_backup(data_root: Path, destination: Path, *, api_port: int = 8000) -> dict[str, Any]:
    started = time.perf_counter()
    source = data_root.expanduser().resolve(strict=True)
    backup_path = destination.expanduser().resolve()
    if backup_path.exists():
        raise BackupError("backup destination already exists; no files were changed")
    if _inside(backup_path, source) or backup_path == source:
        raise BackupError("backup destination must be outside the application data root")
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    worker_lock = _assert_quiescent(source, api_port)
    staging = Path(tempfile.mkdtemp(prefix=f".{backup_path.name}.partial-", dir=backup_path.parent))
    try:
        files_root = staging / "files"
        files_root.mkdir()
        entries: list[dict[str, Any]] = []
        for source_file, relative in _iter_state_files(source):
            target_file = files_root / relative
            if source_file.suffix.casefold() in {".sqlite", ".sqlite3", ".db"}:
                _sqlite_backup(source_file, target_file)
                method = "sqlite_online_backup"
            else:
                target_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source_file, target_file)
                method = "file_copy"
            entries.append(
                {
                    "path": relative.as_posix(),
                    "size_bytes": target_file.stat().st_size,
                    "sha256": _sha256(target_file),
                    "method": method,
                }
            )
        manifest = {
            "format_version": BACKUP_FORMAT_VERSION,
            "created_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
            "source_data_root": str(source),
            "consistency": "API stopped; worker OS lock held; SQLite online backup API used",
            "configuration": _configuration_metadata(source, api_port),
            "files": entries,
            "iceberg_tables": _catalog_inventory(source, scan_snapshots=False),
        }
        (staging / MANIFEST_NAME).write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        _verify_manifest_files(staging, manifest)
        if backup_path.exists():
            raise BackupError("backup destination appeared during backup; no files were replaced")
        os.replace(staging, backup_path)
        total_bytes = sum(entry["size_bytes"] for entry in entries)
        return {
            "status": "BACKUP_VERIFIED",
            "backup_path": str(backup_path),
            "file_count": len(entries),
            "total_bytes": total_bytes,
            "sqlite_online_backup_count": sum(
                entry["method"] == "sqlite_online_backup" for entry in entries
            ),
            "iceberg_table_count": len(manifest["iceberg_tables"]),
            "duration_seconds": round(time.perf_counter() - started, 3),
        }
    finally:
        worker_lock.release()
        if staging.exists():
            shutil.rmtree(staging)


def _manifest(backup_path: Path) -> dict[str, Any]:
    manifest_path = backup_path / MANIFEST_NAME
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BackupError("backup manifest is missing or invalid") from exc
    if manifest.get("format_version") != BACKUP_FORMAT_VERSION:
        raise BackupError("unsupported backup manifest version")
    if not isinstance(manifest.get("files"), list):
        raise BackupError("backup manifest has no file inventory")
    return manifest


def _manifest_relative_path(value: Any) -> Path:
    if not isinstance(value, str):
        raise BackupError("backup manifest contains a non-string path")
    relative = PurePosixPath(value)
    if (
        relative.is_absolute()
        or not relative.parts
        or any(part in {"", ".", ".."} for part in relative.parts)
    ):
        raise BackupError("backup manifest contains an invalid relative path")
    return Path(*relative.parts)


def _verify_manifest_files(backup_path: Path, manifest: dict[str, Any]) -> list[Path]:
    files_root = backup_path / "files"
    verified: list[Path] = []
    for entry in manifest["files"]:
        if not isinstance(entry, dict):
            raise BackupError("backup manifest has an invalid file entry")
        relative = _manifest_relative_path(entry.get("path"))
        file_path = files_root / relative
        if not _inside(file_path.resolve(), files_root.resolve()) or not file_path.is_file():
            raise BackupError(f"backup file is missing or outside its files root: {relative}")
        if file_path.stat().st_size != entry.get("size_bytes"):
            raise BackupError(f"backup file size does not match the manifest: {relative}")
        if _sha256(file_path) != entry.get("sha256"):
            raise BackupError(f"backup file hash does not match the manifest: {relative}")
        verified.append(relative)
    return verified


def _verify_restored_files(data_root: Path, manifest: dict[str, Any]) -> None:
    for entry in manifest["files"]:
        relative = _manifest_relative_path(entry.get("path"))
        file_path = data_root / relative
        if file_path.is_symlink() or not file_path.is_file():
            raise BackupError(f"restored file is missing or linked: {relative}")
        if file_path.stat().st_size != entry.get("size_bytes"):
            raise BackupError(f"restored file size does not match the manifest: {relative}")
        if _sha256(file_path) != entry.get("sha256"):
            raise BackupError(f"restored file hash does not match the manifest: {relative}")


def _iceberg_restore_report(data_root: Path) -> list[dict[str, Any]]:
    return _catalog_inventory(data_root, scan_snapshots=True)


def restore_backup(backup_path: Path, target_root: Path) -> dict[str, Any]:
    started = time.perf_counter()
    source = backup_path.expanduser().resolve(strict=True)
    manifest = _manifest(source)
    target = target_root.expanduser().resolve()
    recorded_root = Path(manifest["source_data_root"]).expanduser().resolve()
    if os.path.normcase(str(target)) != os.path.normcase(str(recorded_root)):
        raise BackupError(
            "this backup contains absolute Iceberg file references; "
            "restore must use its recorded data-root path"
        )
    if target.exists():
        raise BackupError("restore target already exists; it will not be overwritten")
    verified_files = _verify_manifest_files(source, manifest)
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{target.name}.restore-", dir=target.parent))
    try:
        files_root = source / "files"
        for relative in verified_files:
            source_file = files_root / relative
            target_file = staging / relative
            target_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_file, target_file)
        for relative in verified_files:
            if relative.suffix.casefold() in {".sqlite", ".sqlite3", ".db"}:
                _integrity_check(staging / relative)
        _verify_restored_files(staging, manifest)
        os.replace(staging, target)
        restored_iceberg = _iceberg_restore_report(target)
        expected_tables = manifest.get("iceberg_tables", [])
        expected_ids = {
            tuple(item["identifier"]): (
                item.get("current_snapshot_id"),
                tuple(snapshot["snapshot_id"] for snapshot in item.get("snapshots", [])),
            )
            for item in expected_tables
        }
        actual_ids = {
            tuple(item["identifier"]): (
                item.get("current_snapshot_id"),
                tuple(snapshot["snapshot_id"] for snapshot in item.get("snapshots", [])),
            )
            for item in restored_iceberg
        }
        if actual_ids != expected_ids:
            raise BackupError(
                "restored Iceberg table or snapshot inventory does not match the manifest"
            )
        return {
            "status": "RESTORE_VERIFIED",
            "target_root": str(target),
            "file_count": len(verified_files),
            "sqlite_integrity": "ok",
            "iceberg_table_count": len(restored_iceberg),
            "snapshot_scans": [
                {
                    "table": item["identifier"],
                    "snapshot_id": snapshot["snapshot_id"],
                    "row_count": snapshot["row_count"],
                    "numeric_sums": snapshot["numeric_sums"],
                }
                for item in restored_iceberg
                for snapshot in item["snapshots"]
            ],
            "duration_seconds": round(time.perf_counter() - started, 3),
        }
    finally:
        if staging.exists():
            shutil.rmtree(staging)
