from __future__ import annotations

from decimal import Decimal
from typing import Any

import duckdb
import pyarrow as pa

from lakeguard.domain.contracts import DatasetContract, FieldContract
from lakeguard.lakehouse.publisher import (
    IcebergPublisher,
    PublicationResult,
    canonical_candidate_hash,
    iceberg_schema_from_contract,
    schema_fingerprint,
    table_identifier_for_dataset,
)


def sales_gold_contract(source: DatasetContract) -> DatasetContract | None:
    fields = {field.name: field for field in source.fields}
    if not (
        "order_id" in fields
        and "customer_id" in fields
        and "amount" in fields
        and fields["amount"].type == "decimal"
        and not fields["amount"].nullable
    ):
        return None
    return DatasetContract(
        fields=[
            FieldContract(name="source_silver_snapshot_id", type="string", nullable=False),
            FieldContract(name="source_candidate_hash", type="string", nullable=False),
            FieldContract(name="order_count", type="int64", nullable=False),
            FieldContract(
                name="total_amount",
                type="decimal",
                precision=38,
                scale=fields["amount"].scale,
                nullable=False,
            ),
        ]
    )


def publish_sales_gold(
    publisher: IcebergPublisher,
    *,
    dataset_id: str,
    run_id: str,
    source_contract: DatasetContract,
    silver_snapshot_id: str,
    silver_candidate_hash: str,
) -> PublicationResult | None:
    """Publish independently checked sales totals from a verified Silver snapshot."""
    contract = sales_gold_contract(source_contract)
    if contract is None:
        return None
    silver_id = table_identifier_for_dataset(dataset_id, publisher.namespace)
    silver = publisher.scan_snapshot(silver_id, silver_snapshot_id)
    source_fp = schema_fingerprint(iceberg_schema_from_contract(source_contract))
    if not silver.num_rows or canonical_candidate_hash(silver, source_fp) != silver_candidate_hash:
        raise ValueError("Silver snapshot does not match its verified candidate")
    amounts = silver.column("amount").to_pylist()
    expected_total = sum(amounts, Decimal(0))
    with duckdb.connect() as connection:
        connection.register("silver", silver)
        count, non_null, total = connection.execute(
            "SELECT count(*), count(amount), sum(amount) FROM silver"
        ).fetchone()
    if count != silver.num_rows or non_null != count or total != expected_total:
        raise ValueError("Gold aggregation failed independent verification")
    schema = iceberg_schema_from_contract(contract).as_arrow()
    rows: list[dict[str, Any]] = [
        {
            "source_silver_snapshot_id": silver_snapshot_id,
            "source_candidate_hash": silver_candidate_hash,
            "order_count": count,
            "total_amount": total,
        }
    ]
    candidate = pa.Table.from_pylist(rows, schema=schema)
    gold = publisher.gold_publisher()
    intent = publisher.gold_intent_for_run(run_id)
    base = (
        intent.expected_base_snapshot_id
        if intent is not None
        else gold.current_snapshot_id(dataset_id, layer="gold")
    )
    return gold.publish(
        dataset_id=dataset_id,
        run_id=run_id,
        contract=contract,
        candidate=candidate,
        layer="gold",
        expected_base_snapshot_id=base,
    )
