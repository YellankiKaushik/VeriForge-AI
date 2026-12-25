"""Check tracked release files and optional new Git commit identities without printing values."""

from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

PRIVATE_PATH = re.compile(
    rb"[A-Za-z]:[\\\\/]+Users[\\\\/]+[^\\\\/\s`<>]+", re.IGNORECASE
)
EMAIL = re.compile(rb"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
PRIVATE_POSIX_PATH = re.compile(rb"/(?:Users|home)/[^/\s]+", re.IGNORECASE)
SECRET = re.compile(
    rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"
    rb"|\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b"
    rb"|\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}\b|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"
)
FORBIDDEN_PARTS = {".venv", "node_modules", ".next", ".tooling", "__pycache__", "var"}
FORBIDDEN_SUFFIXES = {".sqlite", ".db", ".parquet", ".pem", ".key", ".log"}


def inspect_file(path: Path, data: bytes) -> list[str]:
    findings = []
    if (
        any(part in FORBIDDEN_PARTS for part in path.parts)
        or path.suffix.lower() in FORBIDDEN_SUFFIXES
        or re.search(r"\.(?:sqlite|db)-(?:wal|shm|journal)$", path.name, re.IGNORECASE)
        or data.startswith(b"SQLite format 3\0")
        or (path.name.startswith(".env") and path.name != ".env.example")
    ):
        findings.append("temporary-or-sensitive-file")
    if b"\0" in data:
        return findings
    if PRIVATE_PATH.search(data):
        findings.append("private-windows-path")
    if PRIVATE_POSIX_PATH.search(data):
        findings.append("private-posix-path")
    if any(
        not match.group(1)
        .lower()
        .endswith((b".invalid", b".example", b"example.com", b"example.org"))
        for match in EMAIL.finditer(data)
    ):
        findings.append("email")
    if SECRET.search(data):
        findings.append("credential-pattern")
    return findings


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--commit-range", help="Also require anonymous release identities in this range"
    )
    args = parser.parse_args()
    names = (
        subprocess.check_output(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
        )
        .decode("utf-8")
        .split("\0")
    )
    count = 0
    for name in filter(None, names):
        path = Path(name)
        if path.is_file():
            for finding in inspect_file(path, path.read_bytes()):
                print(f"{finding}: {path.as_posix()}")
                count += 1
    if args.commit_range:
        rows = (
            subprocess.check_output(
                ["git", "log", "--format=%an%x00%ae%x00%cn%x00%ce", args.commit_range]
            )
            .decode("utf-8")
            .splitlines()
        )
        for row in rows:
            if row.split("\0") != [
                "VeriForge AI Release",
                "release@veriforge.invalid",
                "VeriForge AI Release",
                "release@veriforge.invalid",
            ]:
                print("Unexpected author or committer identity in release range")
                count += 1
    print(f"Privacy findings: {count}")
    return int(count != 0)


if __name__ == "__main__":
    raise SystemExit(main())
