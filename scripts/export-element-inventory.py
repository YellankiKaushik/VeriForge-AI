"""Generate a source-backed route, table and event inventory for review."""

from __future__ import annotations

import ast
import sqlite3
import tempfile
from pathlib import Path

from fastapi.routing import APIRoute
from lakeguard.api.app import create_app
from lakeguard.config import Settings

ROOT = Path(__file__).resolve().parents[1]


def schema_name(value: dict) -> str:
    if "$ref" in value:
        return value["$ref"].rsplit("/", 1)[-1]
    if "anyOf" in value:
        return " / ".join(schema_name(item) for item in value["anyOf"])
    return value.get("type", "object")


def dependency_names(dependant) -> set[str]:
    names = set()
    for child in dependant.dependencies:
        names.add(getattr(child.call, "__name__", "unknown"))
        names.update(dependency_names(child))
    return names


def main() -> None:
    lines = [
        "# As-built interface inventory",
        "",
        (
            "Generated from the application routes and checked-in SQLite DDL. "
            "The OpenAPI schema contains field definitions. Dependency names identify "
            "the implemented admission boundaries. Event names below are literal calls "
            "found in source and may omit dynamically constructed events."
        ),
        "",
        "## HTTP routes",
        "",
        "| Method | Path | Dependencies | Request schema | Success responses |",
        "|---|---|---|---|---|",
    ]
    with tempfile.TemporaryDirectory() as directory:
        app = create_app(Settings(data_root=Path(directory)))
        spec = app.openapi()
        for route in app.routes:
            if not isinstance(route, APIRoute):
                continue
            deps = ", ".join(sorted(dependency_names(route.dependant))) or "None"
            for method in sorted(route.methods or ()):
                operation = spec["paths"][route.path][method.lower()]
                body = operation.get("requestBody", {}).get("content", {})
                request = (
                    ", ".join(
                        schema_name(value.get("schema", {})) for value in body.values()
                    )
                    or "None"
                )
                responses = ", ".join(
                    code for code in operation["responses"] if code.startswith("2")
                )
                lines.append(
                    f"| {method} | `{route.path}` | {deps} | {request} | {responses} |"
                )
        app.state.engine.dispose()
    lines += [
        "",
        "## Physical operational tables",
        "",
        (
            "Columns include SQLite types. Refer to [DDL](../database-schema.sql) for "
            "checks, defaults, triggers and complete indexes. Checkpoint and catalog "
            "databases are owned by their respective libraries."
        ),
        "",
        "| Table | Columns | Foreign keys | Indexes |",
        "|---|---|---|---|",
    ]
    with sqlite3.connect(":memory:") as db:
        db.executescript(
            (ROOT / "docs/database-schema.sql").read_text(encoding="utf-8")
        )
        tables = db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
            "ORDER BY name"
        ).fetchall()
        for (table,) in tables:
            safe = '"' + table.replace('"', '""') + '"'
            columns = ", ".join(
                f"{row[1]} {row[2]}" for row in db.execute(f"PRAGMA table_info({safe})")
            )
            foreign = (
                ", ".join(
                    f"{row[3]} → {row[2]}.{row[4]}"
                    for row in db.execute(f"PRAGMA foreign_key_list({safe})")
                )
                or "None"
            )
            indexes = (
                ", ".join(
                    row[1]
                    for row in db.execute(f"PRAGMA index_list({safe})")
                    if not row[1].startswith("sqlite_autoindex")
                )
                or "See DDL"
            )
            lines.append(f"| {table} | {columns} | {foreign} | {indexes} |")
    lines += [
        "",
        "## Literal audit and run events",
        "",
        "| Kind | Name | Source |",
        "|---|---|---|",
    ]
    for source in sorted((ROOT / "backend/lakeguard").rglob("*.py")):
        tree = ast.parse(source.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
                continue
            name = node.func.id
            event = None
            if name == "_event" and len(node.args) >= 3:
                event = node.args[2]
            if name == "_audit":
                event = next(
                    (kw.value for kw in node.keywords if kw.arg == "action"), None
                )
            if isinstance(event, ast.Constant) and isinstance(event.value, str):
                relative = source.relative_to(ROOT).as_posix()
                link = "../../" + relative
                lines.append(
                    f"| {name} | {event.value} | [{relative}:{node.lineno}]({link}#L{node.lineno}) |"
                )
    lines += [
        "",
        (
            "Event payload redaction, retention and authorization require the source and "
            "policy review described in [element records](../../ELEMENT_RECORDS.md). "
            "Tests and recovery evidence are indexed in [the release report](../evidence/rebrand-release.md)."
        ),
    ]
    (ROOT / "docs/components/as-built-inventory.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
