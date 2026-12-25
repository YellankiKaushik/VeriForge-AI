from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from pyiceberg.catalog import Catalog, load_catalog


@dataclass(frozen=True)
class LocalSqlCatalogConfig:
    catalog_name: str
    catalog_database: Path
    warehouse: Path
    namespace: str | None = None

    def __post_init__(self) -> None:
        if self.namespace is None:
            object.__setattr__(self, "namespace", self.catalog_name)


def catalog_name_for_root(data_root: Path) -> str:
    """Keep an existing catalog addressable without relocating Iceberg files."""
    database = data_root / "catalog" / "catalog.sqlite"
    if not database.is_file():
        return "veriforge"
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master")}
        names = set()
        queries = {
            "iceberg_tables": "SELECT DISTINCT catalog_name FROM iceberg_tables",
            "iceberg_namespace_properties": (
                "SELECT DISTINCT catalog_name FROM iceberg_namespace_properties"
            ),
        }
        for table, query in queries.items():
            if table in tables:
                names.update(row[0] for row in connection.execute(query))
    if not names:
        return "veriforge"
    if len(names) != 1 or not names <= {"veriforge", "lakeguard"}:
        raise ValueError("The local Iceberg catalog has an unknown or ambiguous identity.")
    return names.pop()


def open_local_sql_catalog(config: LocalSqlCatalogConfig) -> Catalog:
    """Open the real PyIceberg SQL catalog backed by a local SQLite file."""
    config.catalog_database.parent.mkdir(parents=True, exist_ok=True)
    config.warehouse.mkdir(parents=True, exist_ok=True)
    catalog = load_catalog(
        config.catalog_name,
        type="sql",
        uri=f"sqlite:///{config.catalog_database.resolve().as_posix()}",
        warehouse=str(config.warehouse.resolve()),
    )
    return catalog


def dispose_catalog(catalog: Catalog) -> None:
    """Close the SQLAlchemy pool for a local SQL catalog on Windows-safe shutdown."""
    engine = getattr(catalog, "engine", None)
    if engine is not None:
        engine.dispose()
