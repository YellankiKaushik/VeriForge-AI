# Integrated application evidence

**Date:** 2026-12-24
**Host:** Windows 11, Python 3.11.9, Node 24.16.0, npm 11.9.0
**Data:** Synthetic fixtures only
**Services:** Bound to `127.0.0.1`
**Status:** The implemented local MVP path has passed backend, browser and production-build checks. Capacity, restore and release-wide evidence remain incomplete.

This report adds to the preserved [Phase 0](phase-0.md), [Phase 1](phase-1.md), [Iceberg](phase-2-iceberg.md), and [agent runtime](agent-runtime.md) records. Earlier reports describe the state at their dates. They are historical evidence and are not deleted or rewritten here.

## Verified features

- FastAPI dataset registration, CSV and JSON upload, content hash and raw source storage, run admission, events and reports.
- Deterministic contract validation, exact duplicate removal, missing and invalid value reporting, quarantine after approval, and typed candidate export.
- Independent source ordinal and DuckDB reconciliation before publication, including numeric count/minimum/maximum/sum evidence.
- Persistent SQLite jobs, per dataset admission, scheduled runs, watched folder intake, worker heartbeat, graceful shutdown and startup recovery.
- LangGraph investigator, remediator and reporter roles with SQLite checkpoints, typed output, local Ollama and labeled deterministic rules mode.
- Persistent approve, reject and edit decisions, proposal revisions, expiration, stale hash checks, idempotent decisions and separate-process graph checkpoint resume.
- Actual PyIceberg SQL catalog and warehouse tables, candidate hash and snapshot properties, historical scans, comparison, export, empty-candidate rejection and publication reconciliation.
- Next.js operator screens for overview, datasets, runs, approvals, quality, agents, lakehouse, audit and settings.

## Backend checks

From `backend/` in the workspace:

| Command | Exit | Result |
|---|---:|---|
| `.venv\Scripts\python.exe -m ruff check . ..\tests ..\scripts\check-local-model.py` | 0 | All checks passed. |
| `.venv\Scripts\python.exe -m ruff format --check . ..\tests ..\scripts\check-local-model.py` | 0 | Final rerun: 53 files already formatted. |
| `.venv\Scripts\python.exe -m pytest ..\tests -q --tb=short` | 0 | Final rerun with worker crash recovery: 68 passed in 30.29 seconds. Seven PyIceberg warnings report the expected unmatched delete when initializing an empty table. |
| From workspace root: `backend\.venv\Scripts\python.exe -m pytest tests\test_worker_crash_recovery.py tests\test_iceberg_publication.py tests\test_worker.py -q --tb=short` | 0 | 12 passed in 17.44 seconds. The new process-crash test confirms restart recovery and no duplicate snapshot. Five expected PyIceberg warnings came from existing Iceberg tests. |
| From workspace root: `backend\.venv\Scripts\python.exe -m ruff check tests\test_worker_crash_recovery.py` and `ruff format --check` on that file | 0 | Ruff passed; the test file is formatted. |

During integration, one upload test still searched the former shared raw directory after storage moved under a dataset. Its test path was corrected to the current `inbox-raw/<dataset>/raw` location. A full test run performed beside the browser build and end to end test also hit the checkpoint subprocess's 15 second timeout and the stale upload assertion. The final full backend run was performed alone after correcting the path and passed. The standalone checkpoint restart test also passed in a six-test agent check.

The first full Ruff pass after adding the worker crash test exited 1 on an unsorted import and one 106-character embedded subprocess line. Those style issues were fixed; the final full Ruff and format checks in this section passed.

The suite includes a synthetic CSV acceptance fixture with 10 source rows, two exact duplicates, one approved and quarantined missing customer row, and seven published rows. The clean v2 fixture has eight published rows. A corrupt candidate aggregate check fails independent reconciliation. An extra test verifies that multiple violations on one source row produce one approval disposition. The approved run also resumes in a separate newly started worker process and commits a real Iceberg snapshot from the persisted approval and checkpoint.

The new `tests/test_worker_crash_recovery.py` acceptance case runs worker process 1 against a real local PyIceberg SQL catalog and exits it with code 73 immediately after the publisher returns. At that point the publication intent and Iceberg snapshot are committed, while the run and job are still `PUBLISHING` and `RUNNING`. A new worker process recovers them to `SUCCEEDED` and `DONE`; a second restart leaves the operation tied to the same one eight-row snapshot. The publisher-level ledger-failure test separately checks recovery after a catalog write. A hard process death in the smaller window between the Iceberg catalog commit and its publication-intent SQLite write is still untested, so FR-012 remains partial.

## Frontend and local process checks

| Command or action | Exit/result |
|---|---|
| `npm run lint` | 0, ESLint passed. |
| `npm run typecheck` | 0, TypeScript passed. |
| `npm run build` | 0, production build completed for all listed routes. |
| `npm run test:e2e` | 0, the standard Playwright flow passed in 18.9 seconds; the provider-outage test was skipped by its explicit opt-in guard. |
| `$env:LAKEGUARD_E2E_PROVIDER_OUTAGE='1'; npm run test:e2e -- e2e/provider-outage.spec.ts` | 0, one provider-outage Playwright workflow passed in 15.0 seconds using a closed loopback endpoint and isolated SQLite/Iceberg state. |
| `scripts\start-dev.ps1` | Started API, worker and web app on loopback. `/health/live` and `/login` returned HTTP 200. |
| `scripts\stop-dev.ps1` | Exit 0 after worker completed gracefully and the API and web processes stopped. |

The standard browser workflow registered a dataset, uploaded the synthetic v1 CSV, edited the typed proposal into revision 2, approved it, observed success, and opened the Lakehouse, Data Quality and Agent Operations screens. It then uploaded a second synthetic version, rejected its proposal, and verified that the Lakehouse still showed only the first verified seven row snapshot. The final fresh-install screenshot captured after successful approval is ignored local output at `var/e2e/28b62532-96c1-4259-acca-367b14d5938d/lakehouse.png`. The backend integration test and model demonstration verify a second approved version and its historical snapshot.

The separate provider-outage browser workflow uses a loopback port that is opened and confirmed closed before the app starts. It verifies the settings page says availability was not checked by readiness, runs a synthetic upload against that unavailable endpoint, approves the proposal, and checks the terminal report records a failed Ollama call plus successful rules roles. The UI explicitly states that no successful model response is recorded and that deterministic rules fallback was used. This does not represent a real Ollama inference; the separate local-model evidence below is the real inference test.

## Fresh setup replay and frontend dependency compatibility

The final `scripts\setup.ps1` replay exited 0. The locked Python sync reported 81 resolved packages and 80 checked packages. `npm ci` exited 0, installed 358 packages, and audited 365 packages. The frontend lock now pins the ESLint 10 line at `10.17.0`; lint, typecheck, production build and the browser test above were all rerun after this install. Next.js `eslint-config-next@16.5.3` accepts ESLint `>=9.0.0`, and the [Next.js ESLint documentation](https://nextjs.org/docs/app/api-reference/config/eslint) documents ESLint 10 support. npm still emits peer-range override warnings because `eslint-plugin-import@2.32.0`, `eslint-plugin-jsx-a11y@6.10.2` and `eslint-plugin-react@7.37.5` declare peer ranges ending at ESLint 9. Installation is reproducible with the current lock and checks pass, but the plugin peer metadata should be revisited when compatible releases are available. The previous ESLint 9 selection was deprecated; the [ESLint support table](https://eslint.org/version-support/) marks that release line end of life.

## Real local model execution

Ollama 0.34.4 ran on loopback with `OLLAMA_NO_CLOUD=1`. The installed model was `qwen2.5:0.5b`. The model was downloaded for this local test. No paid API, cloud provider or customer data was used.

The actual integrated command was run from `backend/` with `LAKEGUARD_AGENT_TIMEOUT_SECONDS=60` and exited 0:

```powershell
$env:LAKEGUARD_AGENT_TIMEOUT_SECONDS = '60'
.\.venv\Scripts\python.exe -m lakeguard.demo --provider ollama --model qwen2.5:0.5b
```

The resulting ignored report is `var/demos/7965780e-951f-406a-97fc-e5f64b865d95/demo-report.json`.

| Input/run | Verified result | Model records |
|---|---|---|
| Sales v1, run `6f237a58-5e29-4b21-b1f3-eb7dcb57b266` | 10 raw, 2 duplicates, 1 quarantined, 7 published, candidate hash `f7383979c3d7623605668a2d7385919028ef796cca8c0316d745fb82d2528738` | Investigator, remediator and reporter all reported `ollama`, `qwen2.5:0.5b`, mode `model`, outcome `SUCCESS`. |
| Sales v2, run `ff44c85c-51e5-469e-8262-3d9051fdbc49` | 8 raw, 8 published, candidate hash `ad43326bfa9193cfe1a5933bdf75f5ec6ec97582993b2b92347b325fd619b0af` | Investigator and reporter reported `ollama`, `qwen2.5:0.5b`, mode `model`, outcome `SUCCESS`. The remediator is correctly skipped for the clean input. |

The actual model test made five successful role calls. Token counts are in the ignored report. Runtime timings are recorded as execution provenance and are not represented as benchmarks. The demonstration also replayed an approval idempotency key and received HTTP 422 for an invalid edited rule reference. Its `worker_recreated_before_resume` flag means a new worker object in one Python process. Separately, `test_approved_run_resumes_and_publishes_in_new_worker_process` starts a new Python worker process after durable approval and checks the resulting publication, job, intent and historical scan.

## Real Iceberg history

The same report reads snapshot history and scans from a real local PyIceberg catalog:

| Snapshot ID | Parent | Operation | Rows | Current |
|---|---|---|---:|---|
| `1940468158457453773` | none | append, sales v1 | 7 | no |
| `2285628507869091403` | `1940468158457453773` | delete, sales v2 overwrite step | 0 | no |
| `348421523223882817` | `2285628507869091403` | append, sales v2 overwrite step | 8 | yes |

Both v2 snapshots carry the same publication operation ID and candidate hash. Historical v1 scan returned seven rows totaling `280.00`. The current v2 scan returned eight rows totaling `370.00`. The catalog inspection and test read these real decimal snapshot IDs from PyIceberg. They were not assigned by the application.

Automated tests inject a ledger failure after a catalog write and verify reconciliation against actual snapshot ancestry and candidate content. They also verify that an ambiguous untagged write freezes for recovery, stale base snapshots do not write, replay does not append a second time, and an empty candidate is rejected before intent or table creation.

## Decisions and limitations

- Foundation approval is recorded. ETL Genie code and UI were not reused. Python 3.11.9, FastAPI, DuckDB, PyArrow, PyIceberg 0.12.0, SQLite, LangGraph, Next.js and locked dependencies remain the approved baseline.
- Rules mode is the no model default. Real local Ollama inference has been verified for the integrated roles. The OpenAI compatible local adapter is exercised with a test double only. No remote or paid provider was called.
- The publisher supports layer names `silver` and `gold`, and this workflow publishes to `silver`. A physical Gold table, Gold transformations, OLake, cloud services and multi-user deployment are out of scope for the current V3 MVP.
- Folder paths are configured with `LAKEGUARD_WATCHED_FOLDERS` as a dataset ID to absolute local path map. A watched folder itself is not persisted in the database. Scheduled intervals and run admission are persisted.
- One worker owns the local queue at a time. Automated coverage exercises scheduling, coalescing, duplicate prevention, folder stability, restart deduplication and graceful stop. Extended simultaneous workload, capacity limits and backup/restore objectives have not been measured.
- No performance or capacity benchmark is claimed. No release readiness or security scan is claimed. Formal threat assessment, backup/restore validation, accessibility review and broader operator exercises remain release tasks. The npm install output is recorded as setup evidence, not a release security assessment.

## Remaining release work

The local application is runnable and the primary synthetic flow, edited and rejected browser decisions, worker process resume, post-publication process crash recovery, and provider outage/fallback UI flow have passed. Remaining tasks include hard process death inside the Iceberg commit-to-intent window, field by field endpoint/table/event record completion, and backup/restore and capacity exercises. The requirement ledger leaves these items incomplete where applicable.

## Final hardening update — 2026-12-25

The preceding sections preserve earlier test snapshots and are historical. The final release evidence now records subprocess termination after the actual Iceberg catalog commit and before its SQLite publication-result write, repeated restart reconciliation, physical Gold publication and its own recovery boundary, consistent backup and restoration, bounded capacity tests, accessibility checks, and the refreshed deterministic demo. FR-012 is now PASS. The current backend and browser command results are in [final release evidence](final-release.md); the security assessment remains NOT_TESTED, and sustained scale and complete individual 37-question records remain open.
