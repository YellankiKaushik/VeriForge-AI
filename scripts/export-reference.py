"""Export the local API contract and migrated SQLite schema for documentation."""

from __future__ import annotations

import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from veriforge.api.app import create_app
from veriforge.config import Settings
from veriforge.persistence.migrations import upgrade_database

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="veriforge-reference-") as directory:
        root = Path(directory)
        settings = Settings(data_root=root)
        upgrade_database(settings.database_path)
        with closing(sqlite3.connect(settings.database_path)) as db:
            statements = [
                "\n".join(line.rstrip() for line in row[0].splitlines())
                for row in db.execute(
                    "SELECT sql FROM sqlite_master WHERE sql IS NOT NULL "
                    "AND name NOT LIKE 'sqlite_%' "
                    "ORDER BY CASE type WHEN 'table' THEN 0 ELSE 1 END, name"
                )
            ]
        (ROOT / "docs" / "database-schema.sql").write_text(
            ";\n\n".join(statements) + ";\n", encoding="utf-8"
        )
        app = create_app(settings)
        spec = app.openapi()
        app.state.engine.dispose()
        (ROOT / "docs" / "interfaces" / "openapi.json").write_text(
            json.dumps(spec, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()
