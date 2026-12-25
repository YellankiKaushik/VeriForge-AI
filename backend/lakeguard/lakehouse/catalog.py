from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pyiceberg.catalog import Catalog, load_catalog


@dataclass(frozen=True)
class LocalSqlCatalogConfig:
    catalog_name: str
    catalog_database: Path
    warehouse: Path
    namespace: str = "lakeguard"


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
