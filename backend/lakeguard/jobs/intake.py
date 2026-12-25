from __future__ import annotations

import hashlib
import json
import os
import stat
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.orm import Session, sessionmaker

from lakeguard.api.security import timestamp, utc_now
from lakeguard.ingestion.parser import IngestionError, parse_source
from lakeguard.ingestion.storage import store_raw_bytes
from lakeguard.jobs.scheduler import admit_automatic_run
from lakeguard.persistence.models import AuditEvent, Dataset, Upload


@dataclass(frozen=True)
class FolderBinding:
    dataset_id: str
    directory: Path

    def __post_init__(self) -> None:
        # The dataset identifier is also used as a generated storage directory.
        if str(uuid.UUID(self.dataset_id)) != self.dataset_id:
            raise ValueError("folder binding requires a canonical dataset UUID")


@dataclass(frozen=True)
class IntakeResult:
    dataset_id: str
    file_name: str
    status: str
    run_id: str | None = None


@dataclass(frozen=True)
class FileSignature:
    size: int
    modified_ns: int
    inode: int


def _signature(info: os.stat_result) -> FileSignature:
    return FileSignature(info.st_size, info.st_mtime_ns, info.st_ino)


class FolderIntakeService:
    """Poll explicitly configured local folders. Files are copied and never removed."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        data_root: Path,
        bindings: tuple[FolderBinding, ...],
        *,
        max_bytes: int = 25 * 1024 * 1024,
    ) -> None:
        if max_bytes <= 0 or max_bytes > 25 * 1024 * 1024:
            raise ValueError("folder intake size limit must be between 1 byte and 25 MiB")
        if len({binding.dataset_id for binding in bindings}) != len(bindings):
            raise ValueError("each dataset may have only one watched folder")
        self.session_factory = session_factory
        self.data_root = data_root
        self.bindings = bindings
        self.max_bytes = max_bytes
        self._previous: dict[tuple[str, Path], FileSignature] = {}
        self._completed: dict[tuple[str, Path], tuple[FileSignature, int, str | None]] = {}

    def _register(
        self, binding: FolderBinding, raw: bytes, source_format: str, now: datetime
    ) -> tuple[str, str | None]:
        digest = hashlib.sha256(raw).hexdigest()
        with self.session_factory() as db:
            db.execute(text("BEGIN IMMEDIATE"))
            dataset = db.get(Dataset, binding.dataset_id)
            if dataset is None or dataset.status != "ACTIVE":
                db.commit()
                return "UNAVAILABLE", None
            upload = db.scalar(
                select(Upload).where(Upload.dataset_id == dataset.id, Upload.sha256 == digest)
            )
            if upload is None:
                # Keep storage paths unique per dataset even if two sources have identical bytes.
                storage_root = self.data_root / "inbox-raw" / dataset.id
                if (self.data_root / "inbox-raw").is_symlink() or storage_root.is_symlink():
                    raise IngestionError(
                        "UNSAFE_STORAGE_PATH", "intake storage cannot be a symlink"
                    )
                relative, stored_hash = store_raw_bytes(storage_root, raw, source_format)
                if stored_hash != digest:
                    raise ValueError("stored source hash mismatch")
                raw_path = (Path("inbox-raw") / dataset.id / relative).as_posix()
                upload = Upload(
                    id=str(uuid.uuid4()),
                    dataset_id=dataset.id,
                    sha256=digest,
                    raw_path=raw_path,
                    bytes=len(raw),
                    format=source_format,
                    created_at=timestamp(now),
                )
                db.add(upload)
                db.flush()
                db.add(
                    AuditEvent(
                        id=str(uuid.uuid4()),
                        actor_id="worker",
                        action="UPLOAD_ACCEPTED",
                        resource_type="upload",
                        resource_id=upload.id,
                        correlation_id=upload.id,
                        result="ACCEPTED",
                        payload_json=json.dumps(
                            {
                                "dataset_id": dataset.id,
                                "sha256": digest,
                                "bytes": len(raw),
                                "format": source_format,
                                "source": "watched_folder",
                            },
                            sort_keys=True,
                        ),
                        occurred_at=timestamp(now),
                    )
                )
            result = admit_automatic_run(
                db, dataset=dataset, upload=upload, now=now, source="watched_folder"
            )
            db.commit()
            return result.status, result.run_id

    def tick(self, now: datetime | None = None) -> list[IntakeResult]:
        now = now or utc_now()
        current: dict[tuple[str, Path], FileSignature] = {}
        completed: dict[tuple[str, Path], tuple[FileSignature, int, str | None]] = {}
        results: list[IntakeResult] = []
        for binding in self.bindings:
            with self.session_factory() as db:
                dataset = db.get(Dataset, binding.dataset_id)
                contract_version = (
                    dataset.active_contract_version if dataset and dataset.status == "ACTIVE" else 0
                )
            directory = binding.directory.expanduser().absolute()
            if directory.is_symlink() or not directory.is_dir():
                results.append(IntakeResult(binding.dataset_id, "", "FOLDER_UNAVAILABLE"))
                continue
            try:
                paths = sorted(directory.iterdir(), key=lambda item: item.name.casefold())
            except OSError:
                results.append(IntakeResult(binding.dataset_id, "", "FOLDER_UNAVAILABLE"))
                continue
            for path in paths:
                source_format = {".csv": "csv", ".json": "json"}.get(path.suffix.casefold())
                if source_format is None:
                    continue
                key = (binding.dataset_id, path)
                try:
                    info = path.lstat()
                    if not stat.S_ISREG(info.st_mode) or path.is_symlink():
                        results.append(
                            IntakeResult(binding.dataset_id, path.name, "NOT_REGULAR_FILE")
                        )
                        continue
                    signature = _signature(info)
                    current[key] = signature
                    if signature.size <= 0 or signature.size > self.max_bytes:
                        results.append(IntakeResult(binding.dataset_id, path.name, "INVALID_SIZE"))
                        continue
                    cached = self._completed.get(key)
                    if cached and cached[:2] == (signature, contract_version):
                        completed[key] = cached
                        results.append(
                            IntakeResult(binding.dataset_id, path.name, "DUPLICATE", cached[2])
                        )
                        continue
                    if self._previous.get(key) != signature:
                        results.append(IntakeResult(binding.dataset_id, path.name, "STABILIZING"))
                        continue
                    with path.open("rb") as stream:
                        opened = _signature(os.fstat(stream.fileno()))
                        raw = stream.read(self.max_bytes + 1)
                        finished = _signature(os.fstat(stream.fileno()))
                    after = _signature(path.lstat())
                    if path.is_symlink() or not (signature == opened == finished == after):
                        current.pop(key, None)
                        results.append(IntakeResult(binding.dataset_id, path.name, "STABILIZING"))
                        continue
                    if len(raw) != signature.size or len(raw) > self.max_bytes:
                        results.append(IntakeResult(binding.dataset_id, path.name, "INVALID_SIZE"))
                        continue
                    parse_source(raw, source_format)
                    status, run_id = self._register(binding, raw, source_format, now)
                    if status in {"QUEUED", "DUPLICATE"}:
                        completed[key] = (signature, contract_version, run_id)
                    results.append(IntakeResult(binding.dataset_id, path.name, status, run_id))
                except IngestionError as exc:
                    results.append(IntakeResult(binding.dataset_id, path.name, exc.code))
                except OSError:
                    current.pop(key, None)
                    results.append(IntakeResult(binding.dataset_id, path.name, "READ_FAILED"))
        self._previous = current
        self._completed = completed
        return results
