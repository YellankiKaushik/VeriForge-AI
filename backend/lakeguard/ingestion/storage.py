from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path

from lakeguard.ingestion.parser import IngestionError


def _directory(root: Path, relative: Path) -> Path:
    resolved_root = root.expanduser().resolve()
    resolved_root.mkdir(parents=True, exist_ok=True)
    path = resolved_root / relative
    cursor = resolved_root
    for part in relative.parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise IngestionError("UNSAFE_STORAGE_PATH", "storage directories cannot be symlinks")
        cursor.mkdir(exist_ok=True)
    resolved = path.resolve()
    if not resolved.is_relative_to(resolved_root):
        raise IngestionError("UNSAFE_STORAGE_PATH", "storage path escapes the configured data root")
    return resolved


def store_raw_bytes(root: Path, raw: bytes, source_format: str) -> tuple[str, str]:
    if source_format not in {"csv", "json"}:
        raise IngestionError("UNSUPPORTED_FORMAT", "only CSV and JSON raw files are supported")
    digest = hashlib.sha256(raw).hexdigest()
    directory = _directory(root, Path("raw"))
    destination = directory / f"{digest}.{source_format}"
    if destination.exists():
        if (
            destination.is_symlink()
            or hashlib.sha256(destination.read_bytes()).hexdigest() != digest
        ):
            raise IngestionError(
                "RAW_HASH_CONFLICT", "existing immutable raw source failed hash check"
            )
        return destination.relative_to(root.expanduser().resolve()).as_posix(), digest

    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=".incoming-", suffix=".part", dir=directory
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(file_descriptor, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.rename(temporary, destination)
        except FileExistsError:
            if (
                destination.is_symlink()
                or hashlib.sha256(destination.read_bytes()).hexdigest() != digest
            ):
                raise IngestionError(
                    "RAW_HASH_CONFLICT", "concurrent raw source hash conflict"
                ) from None
        return destination.relative_to(root.expanduser().resolve()).as_posix(), digest
    finally:
        temporary.unlink(missing_ok=True)


def write_artifact(root: Path, relative: Path, content: bytes) -> str:
    if relative.is_absolute() or ".." in relative.parts:
        raise IngestionError(
            "UNSAFE_STORAGE_PATH", "artifact path must be generated beneath data root"
        )
    directory = _directory(root, relative.parent)
    destination = directory / relative.name
    if destination.exists() and destination.is_symlink():
        raise IngestionError("UNSAFE_STORAGE_PATH", "artifact destination cannot be a symlink")
    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=".artifact-", suffix=".part", dir=directory
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(file_descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination.relative_to(root.expanduser().resolve()).as_posix()
