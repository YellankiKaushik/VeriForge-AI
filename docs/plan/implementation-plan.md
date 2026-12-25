# Dependency aware implementation plan and as built status

**Status:** Implemented through the local advanced MVP. Remaining release gaps are listed below.
**Authority:** V3 engineering specification takes precedence over earlier contracts.

## Delivery sequence

| Milestone | Scope and dependencies | Current result | Evidence or exit condition |
|---|---|---|---|
| M0 — Foundation | Environment, isolated ETL Genie review, dependency and behavior experiments, approval | Approved | `docs/evidence/phase-0.md`; ADRs 001–010. |
| M1 — Shared contracts | Python/npm locks, domain and API schemas, SQLite migrations and fixtures | Implemented | Locked dependencies, four migrations and passing tests. |
| M2 — Deterministic data | Upload, CSV/JSON parsing, contracts, profiling, dispositions, export and independent verification | Tested | V3 sales fixtures, 67 backend tests and integrated demo. |
| M3 — Iceberg | Local SQL catalog, overwrite, properties, real history, intent, replay and restart reconciliation | Tested | V1/v2 snapshots, real historical scans, empty candidate and failure injection tests. |
| M4 — Agents/governance | Typed LangGraph roles, providers, checkpoint, interrupt, approve/reject/edit and recovery | Tested, process resume verified | Real Ollama execution, governance tests, and approval resumed by a new worker process through Iceberg publication. |
| M5 — Integrated application | FastAPI, worker, Next.js screens, evidence, publication and UI | Tested | Playwright real backend workflow and local start/stop check. |
| M6 — Autonomous features | Schedules, watched folders, multiple datasets, reports, audit and local model | Tested with limits | `docs/evidence/integration.md`. |
| M7 — Release checks | Restart, recovery, capacity, documentation, CI and release | Partial | Local lint/typecheck/build/E2E passed. Worker crash at catalog commit, backup/restore and capacity remain. |

## Current module ownership

The principal integration owner retains shared schema, Alembic migration, API, dependency lock and release evidence ownership. Module boundaries are `domain/`, `ingestion/`, `quality/`, `persistence/`, `api/`, `jobs/`, `orchestration/`, `agents/`, `lakehouse/`, and the Next.js `frontend/`. Tests under `tests/` exercise those modules and their integrated flows. Detailed files and dependencies are listed in [repository structure](repository-structure.md).

## Scope decisions

- Use the approved Python 3.11.9, FastAPI, SQLite, DuckDB, PyArrow, PyIceberg 0.12.0, LangGraph and Next.js baseline.
- Keep data processing deterministic. Agents return typed recommendations. Policy, approval and verification remain application controlled.
- Keep rules mode available by default. Actual local Ollama inference is verified. The OpenAI compatible local adapter has only test-double evidence.
- The current workflow publishes a Silver table. The V3 spec classifies physical Gold, OLake and cloud as P1.
- No paid API, external service, public deployment, real customer input or remote repository publication was used.

## Remaining gates

1. Exercise a worker process failure during a real catalog commit and verify worker level reconciliation.
2. Extend browser coverage to provider unavailability and a service restart.
3. Validate backup/restore and recovery timing on a copied synthetic workspace.
4. Run a bounded concurrent load and record actual limits. No capacity claim is made yet.
5. Complete the individual component/interface records and connect each requirement to implementation source and evidence.
6. Establish automated CI and finish release review.

See [milestone tracker](milestone-tracker.md), [traceability](../../AUDIT_TRACEABILITY.md), and [integration evidence](../evidence/integration.md).
