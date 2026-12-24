from __future__ import annotations

import json
import sqlite3
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


@dataclass(frozen=True)
class PublicationIntent:
    run_id: str
    operation_id: str
    table_identifier: str
    expected_base_snapshot_id: str | None
    schema_fingerprint: str
    candidate_hash: str
    candidate_rows: int
    state: str = "INTENT"
    write_started: bool = False
    snapshot_id: str | None = None
    snapshot_sequence: tuple[str, ...] = ()
    recovery_reason: str | None = None


class PublicationIntentRepository(Protocol):
    """The operational database must commit writes before returning from these methods."""

    def get(self, operation_id: str) -> PublicationIntent | None: ...

    def create_intent(self, intent: PublicationIntent) -> PublicationIntent: ...

    def mark_write_started(self, operation_id: str) -> PublicationIntent: ...

    def mark_committed(
        self,
        operation_id: str,
        snapshot_id: str,
        snapshot_sequence: Sequence[str],
    ) -> PublicationIntent: ...

    def mark_recovery_required(self, operation_id: str, reason: str) -> PublicationIntent: ...


class SqlitePublicationIntentRepository:
    """SQLite repository against the Alembic-owned `publications` table.

    This adapter deliberately does not create or migrate the table. The integration owner
    supplies a migrated operational connection. Required columns:
    run_id, operation_id, table_identifier, expected_base_snapshot_id,
    schema_fingerprint, candidate_hash, candidate_rows, state, write_started_at,
    snapshot_id, snapshot_sequence_json, recovery_reason, created_at, committed_at.
    """

    def __init__(self, connection: sqlite3.Connection, *, ledger: str = "publications") -> None:
        if ledger not in {"publications", "gold_publications"}:
            raise ValueError("unknown publication ledger")
        self._connection = connection
        self._ledger = ledger

    def _execute(self, statement: str, parameters: tuple = ()) -> sqlite3.Cursor:
        return self._connection.execute(statement.replace("publications", self._ledger), parameters)

    def for_gold(self) -> SqlitePublicationIntentRepository:
        return SqlitePublicationIntentRepository(self._connection, ledger="gold_publications")

    def for_run(self, run_id: str) -> PublicationIntent | None:
        row = self._execute(
            """SELECT run_id, operation_id, table_identifier, expected_base_snapshot_id,
                      schema_fingerprint, candidate_hash, candidate_rows, state,
                      write_started_at, snapshot_id, snapshot_sequence_json, recovery_reason
               FROM publications WHERE run_id = ?""",
            (run_id,),
        ).fetchone()
        return self._from_row(row)

    @staticmethod
    def _from_row(row: sqlite3.Row | tuple | None) -> PublicationIntent | None:
        if row is None:
            return None
        keys = row.keys() if isinstance(row, sqlite3.Row) else None
        get = (lambda key, index: row[key]) if keys else (lambda _key, index: row[index])
        sequence = json.loads(get("snapshot_sequence_json", 10) or "[]")
        return PublicationIntent(
            run_id=get("run_id", 0),
            operation_id=get("operation_id", 1),
            table_identifier=get("table_identifier", 2),
            expected_base_snapshot_id=get("expected_base_snapshot_id", 3),
            schema_fingerprint=get("schema_fingerprint", 4),
            candidate_hash=get("candidate_hash", 5),
            candidate_rows=get("candidate_rows", 6),
            state=get("state", 7),
            write_started=get("write_started_at", 8) is not None,
            snapshot_id=get("snapshot_id", 9),
            snapshot_sequence=tuple(sequence),
            recovery_reason=get("recovery_reason", 11),
        )

    def get(self, operation_id: str) -> PublicationIntent | None:
        row = self._execute(
            """SELECT run_id, operation_id, table_identifier, expected_base_snapshot_id,
                      schema_fingerprint, candidate_hash, candidate_rows, state,
                      write_started_at, snapshot_id, snapshot_sequence_json, recovery_reason
               FROM publications WHERE operation_id = ?""",
            (operation_id,),
        ).fetchone()
        return self._from_row(row)

    def create_intent(self, intent: PublicationIntent) -> PublicationIntent:
        with self._connection:
            existing = self.get(intent.operation_id)
            if existing is not None:
                self._assert_same(existing, intent)
                return existing
            columns = {row[1] for row in self._execute("PRAGMA table_info(publications)")}
            if "id" in columns:
                self._execute(
                    """INSERT INTO publications (
                           id, run_id, operation_id, table_identifier, expected_base_snapshot_id,
                           schema_fingerprint, candidate_hash, candidate_rows, state,
                           write_started_at, snapshot_sequence_json, created_at
                       ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'INTENT', NULL, '[]', ?)""",
                    (
                        str(uuid.uuid4()),
                        intent.run_id,
                        intent.operation_id,
                        intent.table_identifier,
                        intent.expected_base_snapshot_id,
                        intent.schema_fingerprint,
                        intent.candidate_hash,
                        intent.candidate_rows,
                        _now(),
                    ),
                )
            else:
                self._execute(
                    """INSERT INTO publications (
                           run_id, operation_id, table_identifier, expected_base_snapshot_id,
                           schema_fingerprint, candidate_hash, candidate_rows, state,
                           write_started_at, snapshot_sequence_json, created_at
                       ) VALUES (?, ?, ?, ?, ?, ?, ?, 'INTENT', NULL, '[]', ?)""",
                    (
                        intent.run_id,
                        intent.operation_id,
                        intent.table_identifier,
                        intent.expected_base_snapshot_id,
                        intent.schema_fingerprint,
                        intent.candidate_hash,
                        intent.candidate_rows,
                        _now(),
                    ),
                )
        stored = self.get(intent.operation_id)
        if stored is None:
            raise RuntimeError("publication intent insert disappeared")
        return stored

    def mark_write_started(self, operation_id: str) -> PublicationIntent:
        with self._connection:
            current = self.get(operation_id)
            if current is None:
                raise KeyError(operation_id)
            if current.state != "INTENT":
                return current
            if not current.write_started:
                changed = self._execute(
                    """UPDATE publications SET write_started_at = ?
                       WHERE operation_id = ? AND state = 'INTENT'
                         AND write_started_at IS NULL""",
                    (_now(), operation_id),
                ).rowcount
                if changed != 1:
                    raise RuntimeError("publication intent changed during write admission")
        stored = self.get(operation_id)
        if stored is None:
            raise RuntimeError("publication intent disappeared after write admission")
        return stored

    def mark_committed(
        self,
        operation_id: str,
        snapshot_id: str,
        snapshot_sequence: Sequence[str],
    ) -> PublicationIntent:
        with self._connection:
            current = self.get(operation_id)
            if current is None:
                raise KeyError(operation_id)
            sequence_json = json.dumps(list(snapshot_sequence), separators=(",", ":"))
            if current.state == "COMMITTED":
                if current.snapshot_id != snapshot_id or current.snapshot_sequence != tuple(
                    snapshot_sequence
                ):
                    raise RuntimeError("committed publication ledger conflicts with catalog")
                return current
            changed = self._execute(
                """UPDATE publications SET state = 'COMMITTED', snapshot_id = ?,
                          snapshot_sequence_json = ?, recovery_reason = NULL, committed_at = ?
                   WHERE operation_id = ? AND state IN ('INTENT', 'RECOVERY_REQUIRED')""",
                (snapshot_id, sequence_json, _now(), operation_id),
            ).rowcount
            if changed != 1:
                raise RuntimeError("publication intent changed during reconciliation")
        stored = self.get(operation_id)
        if stored is None:
            raise RuntimeError("committed publication ledger row disappeared")
        return stored

    def mark_recovery_required(self, operation_id: str, reason: str) -> PublicationIntent:
        with self._connection:
            changed = self._execute(
                """UPDATE publications SET state = 'RECOVERY_REQUIRED', recovery_reason = ?
                   WHERE operation_id = ? AND state != 'COMMITTED'""",
                (reason[:500], operation_id),
            ).rowcount
            if changed != 1:
                current = self.get(operation_id)
                if current is None:
                    raise KeyError(operation_id)
        stored = self.get(operation_id)
        if stored is None:
            raise RuntimeError("publication recovery row disappeared")
        return stored

    @staticmethod
    def _assert_same(existing: PublicationIntent, new: PublicationIntent) -> None:
        stable_fields = (
            "run_id",
            "table_identifier",
            "expected_base_snapshot_id",
            "schema_fingerprint",
            "candidate_hash",
            "candidate_rows",
        )
        if any(getattr(existing, field) != getattr(new, field) for field in stable_fields):
            raise RuntimeError("operation ID was reused for a different publication intent")
