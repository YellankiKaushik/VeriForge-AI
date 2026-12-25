"""Check relative Markdown links against Git's case-sensitive file inventory."""

from __future__ import annotations

import posixpath
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote


def main() -> int:
    names = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    )
    files = {name.decode("utf-8") for name in names.split(b"\0") if name}
    errors = []
    documents = sorted(name for name in files if name.endswith(".md"))
    for name in documents:
        path = Path(name)
        if not path.exists():
            continue
        text = re.sub(
            r"\x60{3}.*?\x60{3}",
            "",
            path.read_text(encoding="utf-8-sig"),
            flags=re.DOTALL,
        )
        for target in re.findall(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+[^)]*)?\)", text):
            if target.startswith(("http:", "https:", "mailto:", "#", "/")):
                continue
            relative = unquote(target.split("#", 1)[0])
            if not relative:
                continue
            resolved = posixpath.normpath(
                posixpath.join(posixpath.dirname(name), relative)
            )
            if resolved not in files and not any(
                item.startswith(resolved + "/") for item in files
            ):
                errors.append((name, target))
    for name, target in errors:
        print(f"{name} -> {target}")
    print(f"Markdown files: {len(documents)} | broken relative links: {len(errors)}")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
