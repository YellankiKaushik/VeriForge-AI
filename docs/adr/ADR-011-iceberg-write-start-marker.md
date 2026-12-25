# ADR-011: Persist a write-start marker before Iceberg mutation

- **Status:** Accepted
- **Date:** 2026-12-24
- **Decision owner:** Integration lead

## Context

PyIceberg can commit a snapshot before the operational publication ledger records the result. After restart, an unchanged base and no matching snapshot do not prove that the write never started. Retrying could create a duplicate or overwrite an unexpected state.

## Decision

Persist the publication intent with state `INTENT`, then transactionally set `write_started_at` before calling PyIceberg. A new publication also carries the approval-bound `expected_base_snapshot_id`; compare it with a freshly loaded current snapshot before intent persistence or any namespace/table write. A mismatch raises `StaleBaseSnapshotError`. During restart, reconcile any operation-tagged snapshot sequence. If a write-start marker exists but no verified sequence can be found, set `RECOVERY_REQUIRED` and block automatic retry. If no write-start marker exists, verify that the catalog still matches the recorded base before the first write.

## Consequences

The operational `publications` table needs nullable `write_started_at` and `recovery_reason` columns in addition to stable run/operation IDs, table identifier, expected base, schema fingerprint, candidate hash/count, state, snapshot ID/sequence, and timestamps. The service accepts an injected repository and never creates or migrates the table; the integration owner supplies its Alembic-backed adapter. A crash between the marker commit and the actual Iceberg call is conservatively frozen for operator reconciliation.

The publisher's in-process mutex only serializes calls within one instance. The worker still must hold the V3 process-wide OS lock.

## Evidence

`tests/test_iceberg_publication.py` injects a failure after the Iceberg commit but before the ledger commit, restarts the publisher, reloads the real catalog, validates the snapshot sequence and candidate hash, and records the committed result. It also proves a write-started intent with no matching snapshot is frozen without creating a table or retrying, and a stale approval base creates no publication intent or catalog snapshot.
