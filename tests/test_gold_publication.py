from __future__ import annotations

import json
import sqlite3
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from veriforge.demo import run_demo
from veriforge.domain.contracts import DatasetContract
from veriforge.lakehouse.catalog import LocalSqlCatalogConfig, catalog_name_for_root
from veriforge.lakehouse.gold import publish_sales_gold, sales_gold_contract
from veriforge.lakehouse.intents import SqlitePublicationIntentRepository
from veriforge.lakehouse.publisher import IcebergPublisher, table_identifier_for_dataset
from veriforge.persistence.db import make_engine, make_session_factory
from veriforge.persistence.models import GoldPublication, Run


def test_physical_gold_tracks_verified_silver_versions_and_replays(
    tmp_path: Path,
) -> None:
    root = tmp_path / "state"
    result = run_demo(data_root=root)
    dataset_id = result["dataset_id"]
    engine = make_engine(root / "operational.sqlite")
    factory = make_session_factory(engine)
    with factory() as db:
        gold_records = list(db.scalars(select(GoldPublication)))
        assert len(gold_records) == 2
        assert all(record.state == "COMMITTED" for record in gold_records)
        gold_by_run = {record.run_id: record for record in gold_records}
        runs = [db.get(Run, item["run_id"]) for item in result["runs"]]
        assert all(run is not None and run.status == "SUCCEEDED" for run in runs)
    engine.dispose()
    with sqlite3.connect(root / "operational.sqlite") as connection:
        connection.row_factory = sqlite3.Row
        publisher = IcebergPublisher(
            LocalSqlCatalogConfig(
                catalog_name_for_root(root),
                root / "catalog/catalog.sqlite",
                root / "warehouse",
            ),
            SqlitePublicationIntentRepository(connection),
        )
        gold_table = table_identifier_for_dataset(
            dataset_id, publisher.namespace, "gold"
        )
        history = publisher.snapshot_history(gold_table)
        final_snapshots = [item for item in history if item["row_count"] == 1]
        assert len(final_snapshots) == 2
        for index, (run, expected) in enumerate(
            zip(result["runs"], ("280.00", "370.00"), strict=True)
        ):
            silver_id = run["verification"]["snapshot_id"]
            record = gold_by_run[run["run_id"]]
            row = publisher.scan_snapshot(gold_table, record.snapshot_id).to_pylist()[0]
            assert row["source_silver_snapshot_id"] == silver_id
            assert row["total_amount"] == Decimal(expected)
            assert row["order_count"] == (7, 8)[index]
        source_contract = DatasetContract.model_validate_json(
            (Path(__file__).parent / "fixtures/sales_contract.json").read_bytes()
        )
        assert sales_gold_contract(source_contract) is not None
        first_run = result["runs"][0]
        silver_row = publisher.scan_snapshot(
            gold_table, gold_by_run[first_run["run_id"]].snapshot_id
        ).to_pylist()[0]
        replay = publish_sales_gold(
            publisher,
            dataset_id=dataset_id,
            run_id=first_run["run_id"],
            source_contract=source_contract,
            silver_snapshot_id=silver_row["source_silver_snapshot_id"],
            silver_candidate_hash=silver_row["source_candidate_hash"],
        )
        assert replay is not None and replay.already_committed
        assert len(publisher.snapshot_history(gold_table)) == len(history)
        assert json.loads(json.dumps(history)) == list(history)
        print(
            json.dumps(
                {
                    "table": gold_table,
                    "history": history,
                    "versions": [
                        {
                            "run_id": run["run_id"],
                            "gold_snapshot_id": gold_by_run[run["run_id"]].snapshot_id,
                            "silver_snapshot_id": run["verification"]["snapshot_id"],
                            "total_amount": expected,
                        }
                        for run, expected in zip(
                            result["runs"], ("280.00", "370.00"), strict=True
                        )
                    ],
                },
                sort_keys=True,
            )
        )
