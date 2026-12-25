# ADR-003: Durable LangGraph approval checkpoint

- **Status:** Accepted and implemented
- **Date:** 2026-12-24
- **Decision owner:** Maintainer

## Context

Human approval can pause a run across process restarts. Resuming must not grant authority by itself or replay an external mutation.

## Decision

Use LangGraph 1.3.6 with `langgraph-checkpoint-sqlite` 3.2.0 for graph continuation. Persist proposal and simulation in the operational database before a side-effect-free interrupt. Use run ID as thread ID and a pinned graph version. Put only proposal identifiers and revision in the interrupt. Resume with an acknowledgement identifier, then reload and validate the authoritative decision, source/candidate hashes, contract, policy, expiry, and base snapshot before any mutation. Enable strict checkpoint deserialization.

## Consequences

The graph can resume after a new process opens the same checkpoint file. Operational approval state remains authoritative. Graph-version incompatibility or uncertain replay must stop in recovery-required state. Do not put data rows or secrets in checkpoints.

## Evidence and review

An interrupt and decision resumed successfully in a separate Python process against the same SQLite checkpoint file. `tests/test_governance_api.py` also creates and approves a run in the parent process, starts a new worker process, and verifies the committed Iceberg snapshot and durable job/intent completion. Integrated evidence is in `docs/evidence/integration.md`.
