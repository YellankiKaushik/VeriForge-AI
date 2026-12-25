from __future__ import annotations

import base64
import hashlib
import json
import math
import re
import threading
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import pyarrow as pa
from pyiceberg.catalog import Catalog
from pyiceberg.schema import Schema
from pyiceberg.table import Table
from pyiceberg.types import (
    BooleanType,
    DateType,
    DecimalType,
    LongType,
    NestedField,
    StringType,
    TimestamptzType,
)

from veriforge.domain.contracts import DatasetContract
from veriforge.lakehouse.catalog import (
    LocalSqlCatalogConfig,
    dispose_catalog,
    open_local_sql_catalog,
)
from veriforge.lakehouse.intents import (
    PublicationIntent,
    PublicationIntentRepository,
    SqlitePublicationIntentRepository,
)

_IDENTIFIER_PART = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_OPERATION_PREFIX = "lakeguard.publish.v1"


def snapshot_property(properties: Any, name: str) -> Any:
    """Read both generations of publication metadata without accepting conflicts."""
    current = properties.get(f"veriforge.{name}")
    legacy = properties.get(f"lakeguard.{name}")
    if current is not None and legacy is not None and current != legacy:
        raise RecoveryRequiredError("conflicting publication snapshot properties")
    return current if current is not None else legacy


class PublicationError(RuntimeError):
    code = "PUBLICATION_FAILED"


class EmptyCandidateError(PublicationError):
    code = "EMPTY_CANDIDATE"


class SchemaMismatchError(PublicationError):
    code = "SCHEMA_MISMATCH"


class CandidateHashMismatchError(PublicationError):
    code = "CANDIDATE_HASH_MISMATCH"


class StaleBaseSnapshotError(PublicationError):
    code = "STALE_BASE_SNAPSHOT"


class RecoveryRequiredError(PublicationError):
    code = "RECOVERY_REQUIRED"


class OperationConflictError(PublicationError):
    code = "PUBLICATION_OPERATION_CONFLICT"


@dataclass(frozen=True)
class PublicationResult:
    dataset_id: str
    layer: str
    table_identifier: str
    run_id: str
    operation_id: str
    snapshot_id: str
    snapshot_sequence: tuple[str, ...]
    candidate_hash: str
    row_count: int
    reconciled: bool
    already_committed: bool


def _normalized(value: Any) -> Any:
    if isinstance(value, Decimal):
        return {"$decimal": format(value, "f")}
    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise ValueError("candidate timestamps must include a UTC offset")
        return {
            "$timestamp": value.astimezone(UTC)
            .isoformat(timespec="microseconds")
            .replace("+00:00", "Z")
        }
    if isinstance(value, date):
        return {"$date": value.isoformat()}
    if isinstance(value, bytes):
        return {"$binary": base64.b64encode(value).decode("ascii")}
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("candidate contains a non-finite floating point value")
        return value
    if isinstance(value, dict):
        return {key: _normalized(value[key]) for key in sorted(value)}
    if isinstance(value, (list, tuple)):
        return [_normalized(item) for item in value]
    return value


def schema_fingerprint(schema: Schema) -> str:
    """SHA-256 of compact sorted JSON from the Iceberg schema's JSON model dump."""
    serialized = json.dumps(
        schema.model_dump(mode="json", by_alias=True),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


def canonical_candidate_hash(table: pa.Table, fingerprint: str) -> str:
    """Hash logical rows; scan order and Parquet bytes do not affect this value.

    Canonical payload: compact sorted-key JSON containing serialization version 1, the
    schema fingerprint, and row JSON strings sorted lexicographically. Each row string
    stores values in Arrow field order as ``[[field_name, normalized_value], ...]``.
    Decimals, dates, timestamps, and binary values use the tagged encodings in
    ``_normalized``; non-finite floats are rejected. SHA-256 is lowercase hex.
    """
    names = table.column_names
    rows = table.to_pylist()
    canonical_rows = []
    for row in rows:
        values = [[name, _normalized(row[name])] for name in names]
        canonical_rows.append(
            json.dumps(
                values,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            )
        )
    canonical_rows.sort()
    payload = {
        "serialization_version": 1,
        "schema_fingerprint": fingerprint,
        "rows": canonical_rows,
    }
    encoded = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def stable_operation_id(run_id: str, candidate_hash: str) -> str:
    if not run_id or not re.fullmatch(r"[0-9a-f]{64}", candidate_hash):
        raise ValueError("run_id and SHA-256 candidate_hash are required")
    material = f"{_OPERATION_PREFIX}\0{run_id}\0{candidate_hash}".encode()
    return hashlib.sha256(material).hexdigest()


def iceberg_schema_from_contract(contract: DatasetContract) -> Schema:
    """Build stable Iceberg field IDs from the immutable contract field order."""
    type_builders: dict[str, Callable[[Any], Any]] = {
        "string": lambda _field: StringType(),
        "int64": lambda _field: LongType(),
        "decimal": lambda field: DecimalType(precision=field.precision, scale=field.scale),
        "bool": lambda _field: BooleanType(),
        "date": lambda _field: DateType(),
        "timestamp": lambda _field: TimestamptzType(),
    }
    return Schema(
        *[
            NestedField(
                field_id=index,
                name=field.name,
                field_type=type_builders[field.type](field),
                required=not field.nullable,
            )
            for index, field in enumerate(contract.fields, start=1)
        ]
    )


def table_identifier_for_dataset(
    dataset_id: str | UUID, namespace: str, layer: str = "silver"
) -> str:
    try:
        dataset_uuid = UUID(str(dataset_id))
    except (TypeError, ValueError, AttributeError) as exc:
        raise ValueError("dataset_id must be a UUID") from exc
    if layer not in {"silver", "gold"}:
        raise ValueError("layer must be silver or gold")
    _validate_identifier(f"{namespace}.ds_{dataset_uuid.hex}_{layer}", namespace)
    return f"{namespace}.ds_{dataset_uuid.hex}_{layer}"


def _dataset_and_layer(table_identifier: str) -> tuple[str, str]:
    table_name = table_identifier.split(".", 1)[1]
    dataset_hex, layer = table_name.removeprefix("ds_").rsplit("_", 1)
    return str(UUID(hex=dataset_hex)), layer


def _validate_identifier(identifier: str, expected_namespace: str) -> None:
    parts = identifier.split(".")
    if (
        len(parts) != 2
        or parts[0] != expected_namespace
        or any(not _IDENTIFIER_PART.fullmatch(part) for part in parts)
    ):
        raise ValueError("table identifier must be a generated namespace.table name")


def _arrow_schema_matches(candidate: pa.Schema, expected: pa.Schema) -> bool:
    if len(candidate) != len(expected):
        return False
    return all(
        left.name == right.name and left.type == right.type and left.nullable == right.nullable
        for left, right in zip(candidate, expected, strict=True)
    )


def _current_id(table: Table) -> str | None:
    snapshot = table.current_snapshot()
    return str(snapshot.snapshot_id) if snapshot is not None else None


def _snapshot_properties(snapshot: Any) -> dict[str, str]:
    return dict(snapshot.summary.additional_properties)


def _parent_id(snapshot: Any) -> str | None:
    parent = snapshot.parent_snapshot_id
    return str(parent) if parent is not None else None


class IcebergPublisher:
    """Real PyIceberg full-version overwrite with durable intent reconciliation.

    One publisher instance serializes local calls. The worker must additionally hold the
    process-wide OS lock specified by V3 for its lifetime; this class does not substitute
    for that worker ownership boundary.
    """

    def __init__(
        self,
        catalog_config: LocalSqlCatalogConfig,
        intents: PublicationIntentRepository,
        *,
        catalog_factory: Callable[[LocalSqlCatalogConfig], Catalog] = open_local_sql_catalog,
    ) -> None:
        self._config = catalog_config
        self._intents = intents
        self._catalog_factory = catalog_factory
        self._publisher_lock = threading.RLock()

    def _catalog(self) -> Catalog:
        return self._catalog_factory(self._config)

    @property
    def namespace(self) -> str:
        return self._config.namespace

    def gold_publisher(self) -> IcebergPublisher:
        if not isinstance(self._intents, SqlitePublicationIntentRepository):
            raise TypeError("Gold publication requires the SQLite intent repository")
        repository = self._intents.for_gold()
        return IcebergPublisher(self._config, repository, catalog_factory=self._catalog_factory)

    def gold_intent_for_run(self, run_id: str) -> PublicationIntent | None:
        if not isinstance(self._intents, SqlitePublicationIntentRepository):
            raise TypeError("Gold publication requires the SQLite intent repository")
        return self._intents.for_gold().for_run(run_id)

    @contextmanager
    def _catalog_session(self):
        catalog = self._catalog()
        try:
            yield catalog
        finally:
            dispose_catalog(catalog)

    def current_snapshot_id(self, dataset_id: str | UUID, *, layer: str = "silver") -> str | None:
        """Read the current dataset snapshot without changing the catalog."""
        identifier = table_identifier_for_dataset(dataset_id, self._config.namespace, layer)
        with self._catalog_session() as catalog:
            table = self._table_or_none(catalog, identifier)
            return _current_id(table) if table is not None else None

    @staticmethod
    def _table_or_none(catalog: Catalog, identifier: str) -> Table | None:
        namespace = identifier.split(".", 1)[0]
        if not catalog.namespace_exists(namespace):
            return None
        if catalog.table_exists(identifier):
            return catalog.load_table(identifier)
        return None

    @staticmethod
    def _assert_schema(table: Table, expected: Schema, candidate: pa.Table) -> None:
        current_schema = table.schema()
        if schema_fingerprint(current_schema) != schema_fingerprint(expected):
            raise SchemaMismatchError(
                "existing Iceberg table schema differs from candidate contract"
            )
        expected_arrow = current_schema.as_arrow()
        if not _arrow_schema_matches(candidate.schema, expected_arrow):
            raise SchemaMismatchError(
                "Arrow candidate schema differs from the Iceberg table schema"
            )

    def publish(
        self,
        *,
        dataset_id: str | UUID,
        run_id: str,
        contract: DatasetContract,
        candidate: pa.Table,
        layer: str = "silver",
        candidate_hash: str | None = None,
        expected_base_snapshot_id: str | None = None,
    ) -> PublicationResult:
        """Persist intent, full-overwrite, reload, reconcile and record actual snapshots."""
        with self._publisher_lock:
            try:
                dataset_id = str(UUID(str(dataset_id)))
                run_id = str(UUID(str(run_id)))
            except (TypeError, ValueError, AttributeError) as exc:
                raise ValueError("dataset_id and run_id must be UUIDs") from exc
            table_identifier = table_identifier_for_dataset(
                dataset_id, self._config.namespace, layer
            )
            iceberg_schema = iceberg_schema_from_contract(contract)
            _validate_identifier(table_identifier, self._config.namespace)
            if candidate.num_rows <= 0:
                raise EmptyCandidateError("zero-row candidate publication is blocked")
            if candidate.num_columns <= 0:
                raise SchemaMismatchError("candidate must include at least one typed field")
            expected_arrow = iceberg_schema.as_arrow()
            if not _arrow_schema_matches(candidate.schema, expected_arrow):
                raise SchemaMismatchError(
                    "Arrow candidate schema differs from the requested schema"
                )

            fingerprint = schema_fingerprint(iceberg_schema)
            computed_hash = canonical_candidate_hash(candidate, fingerprint)
            if candidate_hash is not None and candidate_hash != computed_hash:
                raise CandidateHashMismatchError(
                    "provided candidate hash does not match logical rows"
                )
            candidate_hash = computed_hash
            operation_id = stable_operation_id(run_id, candidate_hash)

            proposed_intent = PublicationIntent(
                run_id=run_id,
                operation_id=operation_id,
                table_identifier=table_identifier,
                expected_base_snapshot_id=expected_base_snapshot_id,
                schema_fingerprint=fingerprint,
                candidate_hash=candidate_hash,
                candidate_rows=candidate.num_rows,
            )
            intent = self._intents.get(operation_id)
            if intent is None:
                # Compare the approval-bound base before persisting intent or creating a
                # namespace/table. Preflight catalog access is read-only.
                with self._catalog_session() as catalog:
                    existing_table = self._table_or_none(catalog, table_identifier)
                    if existing_table is not None:
                        self._assert_schema(existing_table, iceberg_schema, candidate)
                    current_base = (
                        _current_id(existing_table) if existing_table is not None else None
                    )
                if current_base != expected_base_snapshot_id:
                    raise StaleBaseSnapshotError(
                        "approval-bound base snapshot no longer matches the current catalog"
                    )
                intent = self._intents.create_intent(proposed_intent)
                self._assert_intent_matches(intent, proposed_intent)
            else:
                self._assert_replay_parameters(intent, proposed_intent)
                if intent.expected_base_snapshot_id != expected_base_snapshot_id:
                    raise StaleBaseSnapshotError(
                        "approval-bound base snapshot differs from persisted publication intent"
                    )

            if intent.state == "COMMITTED":
                return self._reconcile_committed(intent, allow_historical=True)

            with self._catalog_session() as catalog:
                operation_matches = self._matching_snapshots(
                    self._table_or_none(catalog, table_identifier), operation_id
                )
            if operation_matches:
                return self._finish_reconciliation(intent, candidate_hash, candidate.num_rows)

            if intent.state == "RECOVERY_REQUIRED":
                self._freeze(
                    intent,
                    intent.recovery_reason or "publication intent is already frozen for recovery",
                )
            if intent.write_started:
                self._freeze(intent, "write had started, but no matching snapshot sequence exists")

            properties = {
                "veriforge.operation_id": operation_id,
                "veriforge.run_id": run_id,
                "veriforge.candidate_hash": candidate_hash,
            }
            write_error: Exception | None = None
            with self._catalog_session() as catalog:
                table = self._table_or_none(catalog, table_identifier)
                current_base = _current_id(table) if table is not None else None
                if current_base != intent.expected_base_snapshot_id:
                    self._freeze(
                        intent,
                        "catalog base changed after publication intent was persisted",
                    )
                if table is None:
                    if intent.expected_base_snapshot_id is not None:
                        self._freeze(
                            intent,
                            "table disappeared after publication intent was persisted",
                        )
                    catalog.create_namespace_if_not_exists(self._config.namespace)
                    table = catalog.create_table(identifier=table_identifier, schema=iceberg_schema)
                else:
                    self._assert_schema(table, iceberg_schema, candidate)

                # The durable marker makes a restart after this point ambiguous unless the
                # operation-tagged snapshot sequence can be found and independently verified.
                intent = self._intents.mark_write_started(operation_id)
                try:
                    table.overwrite(candidate, snapshot_properties=properties)
                except Exception as error:
                    write_error = error

            if write_error is not None:
                with self._catalog_session() as catalog:
                    reloaded = self._table_or_none(catalog, table_identifier)
                    has_matching_sequence = bool(
                        reloaded is not None and self._matching_snapshots(reloaded, operation_id)
                    )
                if has_matching_sequence:
                    try:
                        return self._finish_reconciliation(
                            intent, candidate_hash, candidate.num_rows
                        )
                    except Exception as reconcile_error:
                        self._freeze(
                            intent,
                            f"write raised {type(write_error).__name__}; reconciliation failed: "
                            f"{type(reconcile_error).__name__}",
                        )
                self._freeze(
                    intent,
                    "write raised "
                    f"{type(write_error).__name__} and no verified operation sequence exists",
                )

            try:
                return self._finish_reconciliation(intent, candidate_hash, candidate.num_rows)
            except Exception as error:
                self._freeze(
                    intent,
                    f"post-write verification failed: {type(error).__name__}",
                )

    def reconcile(self, operation_id: str) -> PublicationResult:
        """Inspect catalog state for a previously persisted intent; never perform a write."""
        with self._publisher_lock:
            intent = self._intents.get(operation_id)
            if intent is None:
                raise KeyError(operation_id)
            if intent.state == "COMMITTED":
                return self._reconcile_committed(intent, allow_historical=True)
            try:
                return self._finish_reconciliation(
                    intent, intent.candidate_hash, intent.candidate_rows
                )
            except RecoveryRequiredError as error:
                self._intents.mark_recovery_required(operation_id, str(error))
                raise

    def _finish_reconciliation(
        self, intent: PublicationIntent, candidate_hash: str, expected_rows: int
    ) -> PublicationResult:
        with self._catalog_session() as catalog:
            table = self._table_or_none(catalog, intent.table_identifier)
            if table is None:
                self._freeze(intent, "catalog table is absent during reconciliation")
            sequence = self._verified_sequence(
                table,
                operation_id=intent.operation_id,
                run_id=intent.run_id,
                expected_base=intent.expected_base_snapshot_id,
                schema_fp=intent.schema_fingerprint,
                candidate_hash=candidate_hash,
                expected_rows=expected_rows,
                require_current=True,
            )
        final_snapshot_id = str(sequence[-1].snapshot_id)
        sequence_ids = tuple(str(snapshot.snapshot_id) for snapshot in sequence)
        self._intents.mark_committed(intent.operation_id, final_snapshot_id, sequence_ids)
        dataset_id, layer = _dataset_and_layer(intent.table_identifier)
        return PublicationResult(
            dataset_id=dataset_id,
            layer=layer,
            table_identifier=intent.table_identifier,
            run_id=intent.run_id,
            operation_id=intent.operation_id,
            snapshot_id=final_snapshot_id,
            snapshot_sequence=sequence_ids,
            candidate_hash=candidate_hash,
            row_count=expected_rows,
            reconciled=True,
            already_committed=False,
        )

    def _reconcile_committed(
        self, intent: PublicationIntent, *, allow_historical: bool
    ) -> PublicationResult:
        with self._catalog_session() as catalog:
            table = self._table_or_none(catalog, intent.table_identifier)
            if table is None:
                self._freeze(intent, "committed publication table is absent")
            sequence = self._verified_sequence(
                table,
                operation_id=intent.operation_id,
                run_id=intent.run_id,
                expected_base=intent.expected_base_snapshot_id,
                schema_fp=intent.schema_fingerprint,
                candidate_hash=intent.candidate_hash,
                expected_rows=intent.candidate_rows,
                require_current=not allow_historical,
            )
        sequence_ids = tuple(str(snapshot.snapshot_id) for snapshot in sequence)
        if intent.snapshot_id != sequence_ids[-1] or intent.snapshot_sequence != sequence_ids:
            self._freeze(intent, "committed ledger snapshot sequence differs from catalog")
        dataset_id, layer = _dataset_and_layer(intent.table_identifier)
        return PublicationResult(
            dataset_id=dataset_id,
            layer=layer,
            table_identifier=intent.table_identifier,
            run_id=intent.run_id,
            operation_id=intent.operation_id,
            snapshot_id=sequence_ids[-1],
            snapshot_sequence=sequence_ids,
            candidate_hash=intent.candidate_hash,
            row_count=intent.candidate_rows,
            reconciled=True,
            already_committed=True,
        )

    def scan_snapshot(self, table_identifier: str, snapshot_id: str | int) -> pa.Table:
        _validate_identifier(table_identifier, self._config.namespace)
        with self._catalog_session() as catalog:
            table = self._table_or_none(catalog, table_identifier)
            if table is None:
                raise KeyError(table_identifier)
            try:
                requested = int(snapshot_id)
            except (TypeError, ValueError) as exc:
                raise KeyError(snapshot_id) from exc
            if requested <= 0 or all(
                snapshot.snapshot_id != requested for snapshot in table.metadata.snapshots
            ):
                raise KeyError(snapshot_id)
            return table.scan(snapshot_id=requested).to_arrow()

    def snapshot_history(self, table_identifier: str) -> tuple[dict[str, Any], ...]:
        _validate_identifier(table_identifier, self._config.namespace)
        with self._catalog_session() as catalog:
            table = self._table_or_none(catalog, table_identifier)
            if table is None:
                raise KeyError(table_identifier)
            current = _current_id(table)
            ordered = sorted(
                table.metadata.snapshots, key=lambda snapshot: snapshot.sequence_number
            )
            history = []
            for snapshot in ordered:
                rows = table.scan(snapshot_id=snapshot.snapshot_id).to_arrow().num_rows
                props = _snapshot_properties(snapshot)
                history.append(
                    {
                        "snapshot_id": str(snapshot.snapshot_id),
                        "parent_snapshot_id": _parent_id(snapshot),
                        "committed_at_ms": snapshot.timestamp_ms,
                        "operation": snapshot.summary.operation.value,
                        "row_count": rows,
                        "is_current": str(snapshot.snapshot_id) == current,
                        "operation_id": snapshot_property(props, "operation_id"),
                        "run_id": snapshot_property(props, "run_id"),
                        "candidate_hash": snapshot_property(props, "candidate_hash"),
                    }
                )
            return tuple(history)

    def _verified_sequence(
        self,
        table: Table,
        *,
        operation_id: str,
        run_id: str,
        expected_base: str | None,
        schema_fp: str,
        candidate_hash: str,
        expected_rows: int,
        require_current: bool,
    ) -> tuple[Any, ...]:
        sequence = self._matching_snapshots(table, operation_id)
        if not sequence:
            raise RecoveryRequiredError("no snapshot has this publication operation ID")
        if _parent_id(sequence[0]) != expected_base:
            raise RecoveryRequiredError(
                "operation snapshot sequence does not start at expected base"
            )
        for index, snapshot in enumerate(sequence):
            properties = _snapshot_properties(snapshot)
            if (
                snapshot_property(properties, "operation_id") != operation_id
                or snapshot_property(properties, "run_id") != run_id
                or snapshot_property(properties, "candidate_hash") != candidate_hash
            ):
                raise RecoveryRequiredError("operation snapshot properties do not match intent")
            if index > 0 and _parent_id(snapshot) != str(sequence[index - 1].snapshot_id):
                raise RecoveryRequiredError("matching operation snapshots are not contiguous")
        final_id = str(sequence[-1].snapshot_id)
        current_id = _current_id(table)
        if require_current and current_id != final_id:
            raise RecoveryRequiredError("operation sequence is not the current Iceberg snapshot")
        if not require_current and not self._is_ancestor(table, final_id, current_id):
            raise RecoveryRequiredError("committed operation is not in current snapshot ancestry")

        scanned = table.scan(snapshot_id=sequence[-1].snapshot_id).to_arrow()
        if scanned.num_rows != expected_rows:
            raise RecoveryRequiredError("Iceberg scan row count differs from candidate intent")
        if not _arrow_schema_matches(scanned.schema, table.schema().as_arrow()):
            raise RecoveryRequiredError("Iceberg scan schema differs from table schema")
        actual_hash = canonical_candidate_hash(scanned, schema_fp)
        if actual_hash != candidate_hash:
            raise RecoveryRequiredError("Iceberg scan logical hash differs from candidate intent")
        return sequence

    @staticmethod
    def _matching_snapshots(table: Table | None, operation_id: str) -> tuple[Any, ...]:
        if table is None:
            return ()
        matches = [
            snapshot
            for snapshot in table.metadata.snapshots
            if snapshot_property(_snapshot_properties(snapshot), "operation_id") == operation_id
        ]
        return tuple(sorted(matches, key=lambda snapshot: snapshot.sequence_number))

    @staticmethod
    def _is_ancestor(table: Table, ancestor_id: str, descendant_id: str | None) -> bool:
        if descendant_id is None:
            return False
        by_id = {str(snapshot.snapshot_id): snapshot for snapshot in table.metadata.snapshots}
        cursor = descendant_id
        while cursor is not None:
            if cursor == ancestor_id:
                return True
            snapshot = by_id.get(cursor)
            cursor = _parent_id(snapshot) if snapshot is not None else None
        return False

    @staticmethod
    def _assert_intent_matches(stored: PublicationIntent, proposed: PublicationIntent) -> None:
        stable_fields = (
            "run_id",
            "table_identifier",
            "expected_base_snapshot_id",
            "schema_fingerprint",
            "candidate_hash",
            "candidate_rows",
        )
        if any(getattr(stored, field) != getattr(proposed, field) for field in stable_fields):
            raise OperationConflictError("stable operation ID is already bound to different intent")

    @staticmethod
    def _assert_replay_parameters(stored: PublicationIntent, proposed: PublicationIntent) -> None:
        replay_fields = (
            "run_id",
            "table_identifier",
            "schema_fingerprint",
            "candidate_hash",
            "candidate_rows",
        )
        if any(getattr(stored, field) != getattr(proposed, field) for field in replay_fields):
            raise OperationConflictError("stable operation ID is already bound to different data")

    def _freeze(self, intent: PublicationIntent, reason: str) -> None:
        self._intents.mark_recovery_required(intent.operation_id, reason)
        raise RecoveryRequiredError(reason)
