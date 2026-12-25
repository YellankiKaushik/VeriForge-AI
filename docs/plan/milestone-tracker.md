# Milestone tracker

**Updated:** 2026-12-24  
**Overall status:** The local advanced MVP flow runs and passes its core acceptance checks. Release hardening remains open.

| Milestone | Status | Verified evidence | Remaining gate |
|---|---|---|---|
| M0 — Foundation | Complete and approved | `docs/evidence/phase-0.md`, approved architecture and ADRs | None for the approved local baseline. |
| M1 — Shared contracts | Complete for the MVP interfaces | Four SQLite migrations, locked Python and npm dependencies, typed domain and API models | Add CI and complete the full per-element documentation review. |
| M2 — Deterministic ingestion and quality | Complete and tested | `docs/evidence/integration.md`; CSV/JSON, contracts, duplicate/missing/schema handling, approval quarantine, independent reconciliation | Wider dataset and file-size capacity tests remain unmeasured. |
| M3 — Real Iceberg | Complete and tested | `docs/evidence/integration.md`; real v1/v2 scans and delete/append overwrite history, properties, replay and crash reconciliation | No external writers, physical Gold table and snapshot expiration are supported in this MVP. |
| M4 — Agents and governance | Implemented and tested | `docs/evidence/integration.md`; real local Ollama roles, persistent approval, reject/edit/expire, stale protection and approved resume in a new worker process through publication | Verify worker process failure during an ambiguous catalog commit. |
| M5 — Integrated vertical slice | Complete and browser tested | `docs/evidence/integration.md`; HTTP, worker, edit/approve/reject, report, actual publication and Lakehouse browser workflow | Add browser coverage for interrupted service recovery. |
| M6 — Autonomous MVP features | Implemented and tested with known scope limits | Scheduled worker, folder intake, multiple datasets, quality/agent reports, audit, snapshot compare/export, rules and real local provider | OpenAI compatible local adapter has test-double evidence only. No physical Gold workflow. |
| M7 — Release hardening | Incomplete | Local Ruff, TypeScript, frontend production build and browser test passed | Worker crash at catalog commit, backup/restore, capacity exercise, broader accessibility review, CI and release review remain. |

## Requirement status

The detailed evidence and PASS/PARTIAL/DEFERRED decisions are in [AUDIT_TRACEABILITY.md](../../AUDIT_TRACEABILITY.md). FR-006 passed its separate worker process resume check. FR-012 remains partial because process failure during a full integrated catalog write has not been simulated. Performance, capacity and restore objectives are not claimed. Preserve synthetic-only scope and loopback service binding.

## Delivery history

The baseline and feature sequence is recorded in local Git. The integration commits cover the initial repository, deterministic engine, API and approval workflow, Iceberg publisher, LangGraph, Next.js control center, scheduled intake, audit/report integration and the final verification fixes. The specific hashes are available with `git log --oneline` in this workspace. No repository was published externally.
