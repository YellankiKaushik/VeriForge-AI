"""Run the deterministic demo and selected real tests for a readable evidence summary."""

from __future__ import annotations

import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from veriforge.config import REPOSITORY_ROOT
from veriforge.workspace import claim_workspace


def main() -> int:
    claim_workspace(REPOSITORY_ROOT, REPOSITORY_ROOT / "var")
    logs = REPOSITORY_ROOT / "var" / "evidence-runs"
    logs.mkdir(parents=True, exist_ok=True)
    run_id = str(uuid4())
    demo = subprocess.run(
        [sys.executable, "-m", "veriforge.demo", "--provider", "rules", "--summary"],
        cwd=REPOSITORY_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    (logs / f"{run_id}-demo.stderr.log").write_text(demo.stderr, encoding="utf-8")
    print(demo.stdout.rstrip())
    print(f"Demo exit: {demo.returncode}")
    if demo.stderr:
        print("Demo diagnostics retained in the private local evidence log.")
    if demo.returncode:
        return demo.returncode
    tests = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "tests/test_quality_pipeline.py",
            "tests/test_gold_publication.py",
            "tests/test_guided_demo.py",
            "tests/test_veriforge_migration.py",
        ],
        cwd=REPOSITORY_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    (logs / f"{run_id}-tests.log").write_text(tests.stdout + tests.stderr, encoding="utf-8")
    summaries = re.findall(r"\d+ (?:passed|failed|error|errors|skipped)[^\n]*", tests.stdout)
    print("Selected tests: " + (summaries[-1] if summaries else "see private local log"))
    print(f"Test exit: {tests.returncode}")
    timestamp = datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(timespec="seconds")
    print("Evidence time: " + timestamp)
    return tests.returncode


if __name__ == "__main__":
    raise SystemExit(main())
