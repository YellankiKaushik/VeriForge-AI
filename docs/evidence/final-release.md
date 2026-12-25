# Final local release verification

This report describes an earlier release candidate. See [final acceptance](final-migration.md) and the [project closure audit](project-closure.md) for the published VeriForge release and current verification.

**Verification date:** 2026-12-25 (IST)

**Environment:** Windows 11, Python 3.11.9, Node 24.16.0, npm 11.9.0

**Data:** synthetic fixtures and isolated temporary application roots

**Network exposure:** local services bound to loopback

**Release state:** local MVP candidate; not production-ready

## Baseline and source state

The clean release-hardening baseline was commit `009920b212ea3d7efb0695f7f1aced25408dfdec`. The work preserved the subsequent verified local commits `1dd049b` (consistent backup and restoration) and `5d57685` (worker recovery after Iceberg commit). The current source tree adds the hardening changes described below. The final local Git commit is reported in the completion message; no repository was pushed or published.

## Implemented and verified

- CSV and JSON intake, immutable raw-source retention, profiling, deterministic validation, exact duplicate removal, missing-value reporting, quarantine and row-disposition reconciliation.
- Persistent queued jobs, scheduling, watched-folder intake, worker leases and recovery, dataset-scoped admission and queued-job cancellation.
- LangGraph investigator, remediator and reporter roles with SQLite checkpoints, typed proposals, durable approval decisions and restart resume.
- Real local PyIceberg Silver publication, historical scans, snapshot lineage, idempotency and process-crash reconciliation.
- Physical sales Gold Iceberg tables with independently verified totals, Silver snapshot lineage and separate publication ledger.
- Consistent local backup and staged restore verification, with SQLite integrity checks and Iceberg history checks.
- Integrated Next.js operator screens, actual API-backed data, accessible navigation, axe checks and captured synthetic-data portfolio screenshots.

## Deterministic demonstration

Command from repository root:

```powershell
backend\.venv\Scripts\python.exe -m lakeguard.demo --provider rules --summary
```

Exit code 0, 4.04 seconds, completed 2026-12-25 10:34:56 IST. The report records Sales v1 as 10 raw rows, 2 exact duplicates removed, 1 missing-value row, 1 quarantined row and 7 verified Silver rows; Sales v2 has 8 raw and 8 verified rows. Historical Silver is 7 rows totaling 280.00 and current Silver is 8 rows totaling 370.00. Physical Gold snapshots report the same corresponding totals. Actual IDs and the challenge-ready terminal output are in [challenge demo evidence](challenge-demo.md).

The exact requested command without the summary flag, `backend\.venv\Scripts\python.exe -m lakeguard.demo --provider rules`, was run again on the same release candidate and exited 0 in 4.16 seconds. It emitted the full structured report to the terminal.

## Local check results

| Check | Command | Result |
|---|---|---|
| Ruff | `backend\.venv\Scripts\python.exe -m ruff check backend tests scripts` | Exit 0, all checks passed. |
| Formatting | `backend\.venv\Scripts\python.exe -m ruff format --check backend tests scripts` | Exit 0, 61 files already formatted. |
| Backend acceptance suite | `backend\.venv\Scripts\python.exe -m pytest tests -q --ignore=tests/test_api_security_and_admission.py -k "not non_loopback_endpoint and not outside_allowlist"` | Exit 0, 75 passed, 2 deselected, 9 warnings in 67.53 seconds. The security/admission module was excluded from this run; do not interpret this as a complete security test run. |
| Frontend lint | `npm run lint` from `frontend` | Exit 0. |
| Frontend type check | `npm run typecheck` from `frontend` | Final sequential run exit 0. A concurrent typecheck/build attempt first raced on generated `.next/dev/types` files and exited 1; rerunning after build completion passed. |
| Frontend production build | `npm run build` from `frontend` | Exit 0, Next.js 16.5.3 production build completed. |
| Standard Playwright and axe | `npm run test:e2e` from `frontend` | Exit 0, 2 passed, 1 opt-in outage test skipped, 27.3 seconds. axe reported no violations in tested sign-in and workspace states. |
| Provider-outage Playwright | `$env:LAKEGUARD_E2E_PROVIDER_OUTAGE='1'; npm run test:e2e -- e2e/provider-outage.spec.ts` | Exit 0, 1 passed, 14.8 seconds against an intentionally closed loopback endpoint. |
| Crash recovery | `backend\.venv\Scripts\python.exe -m pytest tests/test_worker_crash_recovery.py -q` | Exit 0, 9 passed in 55.95 seconds in the dedicated subprocess run. The final backend suite also included these tests. |
| Backup/restore | `backend\.venv\Scripts\python.exe -m pytest -q -s tests/test_backup_restore.py` | Exit 0, 2 passed. Synthetic backup 0.173 seconds; restore 0.131 seconds; 18 files, 331,922 bytes. |
| Capacity and concurrency | `backend\.venv\Scripts\python.exe -m pytest -q -s tests/test_capacity.py` | Exit 0, 3 passed. Eight submitter threads, 100 queued jobs, 7 duplicates and capacity rejection were exercised; parser and upload boundaries are recorded in [capacity evidence](capacity-concurrency.md). |

The nine backend warnings are PyIceberg `Delete operation did not match any records` warnings produced when `Table.overwrite` starts on a new empty table. The warning is expected for this observed sequence and was not suppressed. npm peer-range overrides between ESLint 10 and several plugins still appear during installation; lint, typecheck and build pass with the current lock. See [dependency notes](dependency-notes.md).

## Real Iceberg and runtime AI evidence

The refreshed deterministic run queried physical Silver snapshots `6391722056085046149` (7 rows, 280.00) and `500433043777313627` (8 rows, 370.00). Its Gold snapshots were `6040062112870494207` (280.00) and `4457062624238807823` (370.00). Publication crash tests hard-exit separate worker processes before catalog commit, after the real catalog commit but before SQLite publication result persistence, and between Silver/Gold completion stages. Restart and repeated recovery preserve one logical publication, correct history and run state. The same evidence verifies Gold failure leaves the run in recovery rather than reporting full success. Details are in [publication evidence](publication-release.md).

Ollama 0.34.4 with the already installed `qwen2.5:0.5b` ran locally with cloud disabled. Investigator, remediator and reporter each returned a validated structured result for the synthetic v1 run (4,281 ms, 125 ms and 640 ms, respectively). A clean v2 reporter response failed count verification and was recorded as `UNVERIFIED_REPORT_COUNTS`; deterministic rules results were explicitly labeled. This is real local inference for the v1 roles, not a throughput result. See [runtime evidence](runtime-release.md).

## Backup, capacity, accessibility and CI

The backup test preserved the operational and checkpoint SQLite state, approval and run records, raw source, audit event, current and historical Silver snapshots, and file hashes. Restore is constrained to the recorded data-root path because catalog references can be absolute. It refuses an active API listener and does not overwrite the existing data directory. The verified scope and recovery steps are in the [backup runbook](../runbooks/backup-restore.md).

The accessibility check covered rendered sign-in and nine workspace screens plus mobile menu focus and Escape behavior. It is evidence for those tested states, not a full conformance claim. Capacity tests cover bounded synthetic cases only; sustained load, memory pressure and multi-hour operation were not measured.

`.github/workflows/local-ci.yml` defines Python lint, formatting and deterministic tests, frontend lint/typecheck/build, and browser/accessibility checks without requiring Ollama or a paid provider. Workflow YAML syntax was parsed locally. GitHub Actions was not remotely run, and no remote CI pass is claimed.

## Security and remaining release limits

The security assessment is **NOT_TESTED**. No pip-audit, npm audit, Bandit, secret scanner, license scanner, or adversarial application security test was run. Dependency inventory is not a license or vulnerability audit. The detailed gap list is in [security assessment status](security-assessment.md). Do not deploy publicly or treat the local MVP as production-ready on this evidence.

Other limits:

- Individual as-built element records do not yet answer the full 37-question template for every API, database table, event, job, agent and resource.
- Gold aggregation is implemented for the documented sales contract shape; other datasets currently publish Silver only.
- Backup restoration requires the original absolute data-root path. The test restores into an isolated staging location and checks the recorded path behavior without overwriting user state.
- Sustained throughput, long-duration worker behavior and production capacity objectives remain unmeasured.
- Remote CI, multi-user deployment, OLake CDC and distributed/cloud deployment are not verified or included in this local release.
- The project does not yet declare its own license; third-party dependency licenses remain with their respective projects.

## Local operation and portfolio evidence

From the repository root, start the API, worker and frontend on loopback with `scripts\start-dev.ps1`; stop them with `scripts\stop-dev.ps1`. Open [http://127.0.0.1:3000](http://127.0.0.1:3000). The API is at [http://127.0.0.1:8000](http://127.0.0.1:8000). Setup, provider configuration, test commands and demo instructions are in [README](../../README.md). Genuine synthetic-data application screenshots are in [`docs/portfolio`](../portfolio/).

The challenge demo command and actual terminal output are ready for a genuine Codex screenshot. Capture it from the running application or terminal; no Codex screenshot was generated, edited or reconstructed by this work.

## Follow-up verification — 2026-12-25

After the technical-element evidence update, the permitted backend test selection was rerun and exited 0 with **75 passed, 2 deselected and 9 warnings in 67.48 seconds**. Ruff lint and formatting passed (61 Python files). Frontend lint, typecheck and production build passed. The standard Playwright/axe run exited 0 with **2 passed and 1 opt-in test skipped in 27.5 seconds**; the isolated provider-outage run exited 0 with **1 passed in 14.8 seconds**.

The deterministic demo was run once more at 2026-12-25 11:00:10 IST and exited 0 in 4.17 seconds. Its exact, concise capture summary, including actual snapshot identifiers and these test results, is in [submission-summary.txt](submission-summary.txt).

The two deselected filters were `non_loopback_endpoint` and `outside_allowlist`; the entire `tests/test_api_security_and_admission.py` module was also excluded. The complete unfiltered backend suite, requested security scanners, license checks, secret scan and adversarial probes were not run under the current session security-testing constraint. `NFR-SEC-001` remains NOT_TESTED. The local test selection must not be presented as a complete security or backend-suite pass.

Documentation now updates stale element answers for commit recovery, queue boundaries, backup/restore, checkpoint recovery, Gold history, accessibility and typed agent operations, and adds 37-question records for publication recovery, runtime/provider execution and operational persistence. The overall per-endpoint, per-database-table and per-event 37-question inventory remains partial; the generated OpenAPI schema and SQLite DDL expose implemented fields but do not constitute those individual records. Remote CI and sustained capacity testing also remain unverified.
