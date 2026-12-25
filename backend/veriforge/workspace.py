"""Guard the local development runtime against accidental cross-workspace use."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from veriforge.config import REPOSITORY_ROOT


def claim_workspace(root: Path, data_root: Path) -> None:
    root, data_root = root.resolve(), data_root.resolve()
    if data_root != root / "var":
        raise ValueError("Development data must be in this workspace's var directory.")
    owner = hashlib.sha256(os.path.normcase(str(root)).encode()).hexdigest()
    marker = data_root / "workspace-owner.json"
    if marker.is_symlink():
        raise ValueError("The workspace ownership marker cannot be a symlink.")
    if marker.exists():
        if json.loads(marker.read_text(encoding="utf-8")) != {"workspace": owner}:
            raise ValueError("Runtime data belongs to another workspace. Restore it explicitly.")
        return
    if data_root.exists() and any(data_root.iterdir()):
        raise ValueError("Existing runtime data has no workspace marker. Back it up and review it.")
    data_root.mkdir(parents=True, exist_ok=True)
    with marker.open("x", encoding="utf-8") as stream:
        json.dump({"workspace": owner}, stream)


if __name__ == "__main__":
    try:
        claim_workspace(REPOSITORY_ROOT, REPOSITORY_ROOT / "var")
    except (ValueError, OSError) as exc:
        raise SystemExit(f"Workspace check failed: {exc}") from exc
