# Phase 2 evidence — real Iceberg publication and reconciliation

**Implementation commits:** `9a107e4`, `938872d` on local branch `work/iceberg`
**Runtime:** Python 3.11.9; PyIceberg 0.12.0; PyArrow 26.0.1; SQLCatalog backed by local SQLite
**Scope:** Isolated service and real local-table tests. The root worktree still needs the shared Alembic migration, operational repository wiring, worker OS lock, API endpoints, and integrated evidence.

**Historical note:** This report preserves the Iceberg branch state when its evidence was written. The shared migration, publisher wiring, worker, API, browser and integrated Iceberg evidence have since been added and tested. See `docs/evidence/integration.md`.

## Implemented behavior

- `IcebergPublisher.publish(dataset_id, run_id, contract, candidate, ...)` creates a deterministic table identifier from the dataset UUID and layer. The default layer is Silver; the caller can request a separate Gold identifier. Field IDs follow the immutable contract field order, and supported contract types map to explicit Iceberg types.
- Candidates are nonempty, schema-checked Arrow tables. The publisher computes a stable SHA-256 logical hash over typed rows and schema, rejecting a supplied mismatch.
- A `PublicationIntentRepository` must persist run/operation IDs, table identifier, expected base snapshot, schema fingerprint, candidate hash/count, write-start marker, status, recovery reason, and committed snapshot sequence. `SqlitePublicationIntentRepository` is an adapter for the migrated operational `publications` table; it does not create or alter the schema.
- After persisting intent and write-start marker, the service calls real `table.overwrite`, opens a fresh SQL catalog, validates operation properties and contiguous ancestry, requires the final matching snapshot to be current, scans it, and compares logical hash and row count before recording commit.
- Replaying a committed operation validates its actual snapshot and scan and does not write again. A later valid LakeGuard snapshot may be current; the replayed result must remain in current ancestry.
- `publish(..., expected_base_snapshot_id=...)` checks the approval-bound base against a freshly loaded catalog before it persists a new intent. A stale base raises `StaleBaseSnapshotError`; the test verifies no intent is created and the existing table history/current snapshot are unchanged. The expected base is also bound to a persisted operation so a retry cannot silently change the approval context.
- Empty candidate publication is rejected before creating an intent or table. Stale base, started write with no matching operation sequence, unexpected snapshot ancestry, and verification failure are frozen as recovery required.
- `scan_snapshot` and `snapshot_history` operate on actual PyIceberg IDs and scans. Snapshot IDs are returned as decimal strings.

## Canonical logical hash

`schema_fingerprint(schema)` serializes `schema.model_dump(mode="json", by_alias=True)` as UTF-8 JSON with sorted keys and compact separators, then SHA-256 hashes it. `canonical_candidate_hash(table, fingerprint)` converts each Arrow row in field order to a compact sorted-key JSON string of `[[field_name, normalized_value], ...]`; sorts those row strings lexicographically; and hashes the compact sorted-key JSON payload `{"serialization_version":1,"schema_fingerprint":fingerprint,"rows":row_strings}`. Decimal, date, timezone-aware timestamp, and binary values use tagged encodings; non-finite floats and naive datetimes are rejected. Thus row order returned by Parquet scans does not change the candidate hash.

The integration owner should use `iceberg_schema_from_contract(contract)`, `schema_fingerprint(schema)`, then `canonical_candidate_hash(candidate, fingerprint)` when the candidate is formed so the value written by the data engine matches the value independently recomputed from a snapshot scan.

## Verification

From `work/iceberg`, using the existing isolated backend environment from the root workspace:

| Command | Exit | Result |
|---|---:|---|
| `$env:PYTHONPATH = (Join-Path (Get-Location) 'backend'); ..\\..\\backend\\.venv\\Scripts\\ruff.exe check backend\\lakeguard\\lakehouse tests\\test_iceberg_publication.py` | 0 | Ruff reported all checks passed. |
| Same `PYTHONPATH`; `..\\..\\backend\\.venv\\Scripts\\ruff.exe format --check backend\\lakeguard\\lakehouse tests\\test_iceberg_publication.py` | 0 | Five files already formatted. |
| Same `PYTHONPATH`; `..\\..\\backend\\.venv\\Scripts\\python.exe -m pytest tests\\test_iceberg_publication.py -q` | 0 | **9 passed** in 1.94 s. Five expected PyIceberg warnings reported that the initial empty-table overwrite delete matched no rows. |

The test fixture creates a disposable SQLite SQL catalog, a real warehouse, and a test-only SQLite operational `publications` table. It does not fabricate snapshot IDs. The real operation output from an isolated command was:

| Version | Snapshot sequence | Final snapshot | Rows | Candidate hash |
|---|---|---|---:|---|
| V1 | `9071609089228517154` | `9071609089228517154` | 2 | `3d0f39cd4c9cb14a888f7f78930e7c7b4aaed53deb0c0d95467b62647faa106b` |
| V2 | `5340479488699215601` (`delete`), `30600369953288476` (`append`) | `30600369953288476` | 3 | `c44b730d45109b72c92f8e59160f62cd3e4da4d17abccf647605c3e4d5a9c0e7` |

V2's delete snapshot parent was V1; its append snapshot parent was the delete snapshot and was current. Both V2 snapshots carried the same `lakeguard.operation_id`, run ID, and candidate hash. Historical scans returned V1's original two rows and V2's three rows with matching canonical hashes. V2 IDs/hash and the current pointer were read from the actual catalog.

The fault-injection test made the operational ledger fail after the Iceberg commit. A fresh publisher found the two real tagged snapshots, rechecked current ancestry, row count and hash, then marked the intent committed. The ambiguous no-tagged-snapshot and changed-base-during-recovery tests produced `RECOVERY_REQUIRED` and added no Iceberg snapshot. A separate stale approval-base test raised `StaleBaseSnapshotError` before intent persistence and preserved the existing table history/current snapshot.

## Observed development issues and limitations

- The first evidence script imported test helpers without putting `tests/` on `PYTHONPATH` and exited 1. The corrected command added both `backend` and `tests` to `PYTHONPATH`.
- An early one-off run exited 1 during Windows temporary-directory cleanup because SQLAlchemy's catalog pool still held the SQLite file. The publisher now disposes each SQL catalog engine after the operation; the final one-off run exited 0.
- PyIceberg emits `Delete operation did not match any records` when overwriting a newly created empty table. The write still produced a real initial snapshot and passed the scan/hash check. The warning is recorded rather than hidden.
- The operational migration and production database repository are not present in this branch. The SQLite adapter requires the integration-owned table. The publisher uses a per-instance lock only; it does not implement the worker's process-wide OS lock.
- This is local SQLCatalog/SQLite only. It does not validate external writers, remote catalogs, schema evolution, snapshot expiration, disk-full behavior, or API/UI integration.
