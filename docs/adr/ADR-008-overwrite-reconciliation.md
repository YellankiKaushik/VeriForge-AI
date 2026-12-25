# ADR-008: Full overwrite with operation-sequence reconciliation

- **Status:** Accepted and integrated
- **Date:** 2026-12-24
- **Decision owner:** Maintainer

## Context

Each successful LakeGuard run publishes one complete validated version per dataset. A table commit can succeed while the operational ledger or graph is unavailable.

## Decision

Use a stable operation ID derived from run and candidate hash. Persist publication intent before mutation. Perform a complete table overwrite. Put operation ID, run ID, and canonical candidate hash in snapshot properties. After success or exception, reload catalog state and verify a contiguous sequence from the expected base, that the final matching snapshot is current, and that a scan matches candidate hash and row count. Retry only a documented definite pre-commit failure; otherwise freeze for reconciliation. Block empty candidate publication in policy.

## Consequences

One overwrite may create multiple linked snapshots; consumers and recovery must treat them as an operation sequence. The spike observed delete then append. Empty overwrite is destructive and also emitted delete then append. Automatic snapshot expiration and external writers remain unsupported.

## Evidence and review

PyIceberg 0.12.0 produced a two-snapshot sequence for a nonempty overwrite and another two-snapshot sequence for an empty overwrite. Historical scans of both nonempty versions remained possible. At Phase 0, LakeGuard crash reconciliation remained untested; the isolated service tests now cover commit-before-ledger failure and stale-base recovery.

The product adapter now uses the actual overwrite sequence, operation properties, stable operation IDs, canonical logical hashes, an injected durable intent repository, and real snapshot scans. Empty candidates are blocked before intent creation. Current service tests include crash reconciliation and stale-base rejection; see [Phase 2 Iceberg evidence](../evidence/phase-2-iceberg.md). The publisher's process-local lock does not replace the V3 worker OS lock. Operational migration and API integration are owned by the integration lead.
