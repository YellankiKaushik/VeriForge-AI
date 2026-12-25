# ADR-004: Use real PyIceberg tables and snapshots

- **Status:** Accepted and implemented
- **Date:** 2026-12-24
- **Decision owner:** Maintainer

## Context

LakeGuard's lakehouse history and time travel must be actual Iceberg state, not a sequence of Parquet exports or mocked snapshot IDs.

## Decision

Use PyIceberg 0.12.0 with PyArrow 26.0.1 and a local SQLCatalog backed by SQLite for the local MVP. Persist decimal snapshot IDs as strings at API/UI boundaries. Read historical versions by actual snapshot ID.

## Consequences

The catalog and warehouse become critical durable state. Windows warehouse locations must be passed in a form PyIceberg/Arrow can resolve; the spike succeeded with an absolute native Windows path. Real commit ambiguity must be reconciled before retry. No external writers or snapshot expiry are supported in the MVP.

## Evidence and review

Table create, append, overwrite, snapshot properties, historical scan, and empty-candidate rejection are covered by isolated and integrated tests. The current LakeGuard publication flow reads real snapshots and verifies overwrite ancestry. See `docs/evidence/integration.md`.
