"""Export dependency attribution metadata from the existing local locks."""

from __future__ import annotations

import importlib.metadata
import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    lock = tomllib.loads((ROOT / "backend/uv.lock").read_text(encoding="utf-8"))
    lines = [
        "# Dependency inventory",
        "",
        "License fields are reported as supplied by package metadata.",
        "Missing fields require review of the upstream distribution before redistribution.",
        "",
        "## Python lock",
        "",
        "| Package | Version | License metadata |",
        "|---|---|---|",
    ]
    for package in sorted(
        lock["package"], key=lambda item: (item["name"], item["version"])
    ):
        name, version = package["name"], package["version"]
        try:
            distribution = importlib.metadata.distribution(name)
            metadata = distribution.metadata
            license_name = (
                metadata.get("License-Expression") or metadata.get("License") or ""
            )
            if distribution.version != version:
                license_name = ""
        except importlib.metadata.PackageNotFoundError:
            license_name = ""
        license_name = (
            license_name.splitlines()[0].strip()[:100]
            if license_name
            else "Not recorded"
        )
        lines.append(f"| {name} | {version} | {license_name.replace('|', '/')} |")
    lines.extend(
        [
            "",
            "## npm lock",
            "",
            "| Package | Version | License metadata |",
            "|---|---|---|",
        ]
    )
    npm = json.loads((ROOT / "frontend/package-lock.json").read_text(encoding="utf-8"))
    for location, package in sorted(npm["packages"].items()):
        if not location or "version" not in package:
            continue
        name = location.rsplit("node_modules/", 1)[-1]
        license_name = str(package.get("license") or "Not recorded").replace("|", "/")
        lines.append(f"| {name} | {package['version']} | {license_name} |")
    (ROOT / "docs/dependency-inventory.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
