from __future__ import annotations

import pyarrow as pa

from lakeguard.domain.contracts import DatasetContract


def arrow_schema(contract: DatasetContract) -> pa.Schema:
    arrow_types = {
        # PyIceberg 0.12 exposes Iceberg StringType as Arrow large_string.
        "string": pa.large_string(),
        "int64": pa.int64(),
        "decimal": None,
        "bool": pa.bool_(),
        "date": pa.date32(),
        "timestamp": pa.timestamp("us", tz="UTC"),
    }
    fields: list[pa.Field] = []
    for contract_field in contract.fields:
        data_type = arrow_types[contract_field.type]
        if contract_field.type == "decimal":
            data_type = pa.decimal128(contract_field.precision, contract_field.scale)
        fields.append(pa.field(contract_field.name, data_type, nullable=contract_field.nullable))
    return pa.schema(fields)


def candidate_table(contract: DatasetContract, candidate_rows: tuple[dict, ...]) -> pa.Table:
    return pa.Table.from_pylist(list(candidate_rows), schema=arrow_schema(contract))
