"""Check common credential patterns without printing matched values."""

from __future__ import annotations

import argparse
import re
import subprocess
from collections import Counter
from pathlib import Path

PATTERNS = {
    "private-key": re.compile(
        rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"
    ),
    "github-token": re.compile(
        rb"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b"
    ),
    "openai-token": re.compile(rb"\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}\b"),
    "aws-access-key": re.compile(rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", action="store_true")
    args = parser.parse_args()
    names = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    )
    files = [Path(name.decode("utf-8")) for name in names.split(b"\0") if name]
    matches: Counter[str] = Counter()
    for path in files:
        if not path.is_file():
            continue
        data = path.read_bytes()
        for label, pattern in PATTERNS.items():
            if pattern.search(data):
                matches[label] += 1
                print(f"Working tree match: {label} in {path}")
    if args.history:
        process = subprocess.Popen(
            ["git", "log", "--all", "--format=", "--no-ext-diff", "--patch"],
            stdout=subprocess.PIPE,
        )
        assert process.stdout is not None
        for line in process.stdout:
            if line.startswith(b"+") and not line.startswith(b"+++"):
                for label, pattern in PATTERNS.items():
                    if pattern.search(line):
                        matches[f"history-{label}"] += 1
        if process.wait() != 0:
            raise RuntimeError("Git history scan failed")
    print(
        f"Files listed: {len(files)} | history scanned: {args.history} | matches: {dict(matches)}"
    )
    return int(bool(matches))


if __name__ == "__main__":
    raise SystemExit(main())
