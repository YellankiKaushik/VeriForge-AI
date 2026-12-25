# ADR-002: Separate SQLite stores with explicit authority

- **Status:** Accepted and implemented
- **Date:** 2026-12-24
- **Decision owner:** Maintainer

## Context

LakeGuard needs durable operational state, durable graph continuation, and a local PyIceberg catalog. These stores cannot share a cross-store ACID transaction.

## Decision

Use an operational SQLite database as authority for admission, run state, approvals, leases, and publication intent. Use a separate SQLite database for LangGraph checkpoints. Use a separate SQLCatalog database for Iceberg metadata. Keep Iceberg catalog state authoritative for committed snapshots. Use Alembic for LakeGuard-owned schema migrations, foreign keys on every connection, WAL, `synchronous=FULL` for critical stores, bounded busy timeout, and short `BEGIN IMMEDIATE` transitions.

## Consequences

Simple local persistence is available without Docker. Publication and approval handoffs need idempotent intents and explicit reconciliation. The same-host SQLite approach is not a distributed database. Restore must treat the stores, raw files, and warehouse as one consistent set.

## Evidence and review

Two-connection SQLite contention passed on Python sqlite3 3.45.1; WAL, FULL, and per-connection foreign-key settings were observed. Windows exclusive lock behavior passed in a separate-process spike. Product migrations, leases, backup, and restore remain untested.
