"""Real Apache Iceberg catalog and publication support."""

from veriforge.lakehouse.publisher import (
    EmptyCandidateError,
    IcebergPublisher,
    PublicationResult,
    RecoveryRequiredError,
    SchemaMismatchError,
    StaleBaseSnapshotError,
    canonical_candidate_hash,
    iceberg_schema_from_contract,
    schema_fingerprint,
    stable_operation_id,
    table_identifier_for_dataset,
)

__all__ = [
    "EmptyCandidateError",
    "IcebergPublisher",
    "PublicationResult",
    "RecoveryRequiredError",
    "SchemaMismatchError",
    "StaleBaseSnapshotError",
    "canonical_candidate_hash",
    "iceberg_schema_from_contract",
    "schema_fingerprint",
    "stable_operation_id",
    "table_identifier_for_dataset",
]
