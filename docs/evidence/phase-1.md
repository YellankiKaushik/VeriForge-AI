# Phase 1 evidence — deterministic ingestion and quality slice

**Implementation commit:** `ccdd24c` (`feat: add deterministic ingestion and quality slice`)
**Environment:** Windows 11 build 26300; Python 3.11.9; Node 24.16.0; npm 11.9.0
**Scope:** CSV/JSON parsing, contract validation, profiling, exact deduplication, raw storage, candidate export, and a local synthetic CLI demo. This is not yet the integrated HTTP/API, worker, approval, Iceberg, or UI vertical slice.

**Historical note:** This file preserves the tested Phase 1 state when written. The integrated workflow has since been completed and verified to the extent listed in `docs/evidence/integration.md`; remaining partial requirements stay open in `AUDIT_TRACEABILITY.md`.

## Implementation

- `backend/lakeguard/ingestion/parser.py` parses UTF-8 CSV (with optional BOM) and flat JSON arrays. It rejects invalid encoding, duplicate keys/headers, ragged records, nested JSON, non-finite values, schema drift, empty inputs, and row/column excess.
- `backend/lakeguard/ingestion/storage.py` stores raw bytes under a generated SHA-256 filename and records only root-relative paths. It verifies existing content before deduplicating a repeated upload and atomically moves a completed temporary file into place.
- `backend/lakeguard/domain/contracts.py` defines strict typed contracts and row/result records.
- `backend/lakeguard/quality/engine.py` profiles null cells/rows, validates contract types without silent coercion, detects exact duplicates across source columns, preserves 1-based record ordinals, records pending review, and hashes a canonical candidate independent of wall-clock time.
- `backend/lakeguard/quality/export.py` emits deterministic candidate CSV. Rows with critical contract violations are kept in `PENDING_REVIEW`; this phase does not claim they were quarantined or approved.
- `backend/lakeguard/cli.py` runs the V3 sales fixture and writes actual raw bytes, candidate CSV, report JSON, and a hash manifest under the ignored local `var/` directory.

Fixtures include the V3 sales v1 and v2 data, the exact sales contract, and an independent customer dataset.

## Commands and results

| Command (PowerShell) | Exit | Observed result |
|---|---:|---|
| `uv lock --project .` (from `backend/`) | 0 | Resolved 81 packages; wrote `backend/uv.lock` using Python 3.11.9. |
| `uv sync --group dev` (from `backend/`) | 0 | Installed 80 locked packages into the isolated `backend/.venv`; no global Python package changes. |
| `npm install` (from `frontend/`) | 0 | Installed frontend dependencies and audited 372 packages; zero vulnerabilities reported. |
| `npm install --save-dev eslint@10.17.0` (from `frontend/`) | 0 | Replaced the deprecated ESLint 9 release and refreshed `package-lock.json`; npm reported zero vulnerabilities. Peer override warnings were emitted and require follow-up verification with the actual frontend lint/build. |
| `$env:UV_CACHE_DIR=(Join-Path (Get-Location) '.uv-cache'); .\\.venv\\Scripts\\uv.exe lock --check` (from `backend/`) | 0 | Lockfile is current. A first `uv run` without this workspace cache failed because the default sandbox AppData cache denied writes; setting `UV_CACHE_DIR` inside the workspace fixed the runtime command. |
| `$env:UV_CACHE_DIR=(Join-Path (Get-Location) '.uv-cache'); .\\.venv\\Scripts\\uv.exe run --project backend pytest tests -q` (from repository root) | 0 | **18 passed** in 0.13 s. |
| Same environment: `uv run --project backend ruff check backend\\lakeguard tests` | 0 | All checks passed. |
| Same environment: `uv run --project backend ruff format --check backend\\lakeguard tests` | 0 | 11 files already formatted. |
| `backend/.venv/Scripts/python.exe -m lakeguard.cli demo --data-dir var/demo` | 0 | Ran actual V3 sales v1 bytes and wrote a candidate CSV, report, and manifest under ignored `var/demo/`. |

The direct demo reported raw SHA-256 `2b03ae0adb3124150b87aca078561c2c3ae9993f01f57b46bbb8e7b442f7c1c2`, candidate hash `fff442ee2330a1fe33a80844ca24a23d1fb250e8985a9374d8fe6fd8dd6b4720`, raw 10, exact duplicates 2, unique 8, one missing customer cell/row, seven candidate rows, and one pending-review row. The generated candidate CSV was read back in the test and contained seven rows whose exact-decimal amount sum is 280. No publication or human approval is claimed.

## Test coverage and observed limitations

- T01: valid CSV/JSON, invalid UTF-8, malformed/ragged CSV, repeated CSV/JSON field names, nested JSON, non-finite JSON, empty data, size limit, raw hash, repeated raw source, and symlink guard behavior.
- T02: sales v1 expected 10 raw, 2 duplicate, and 1 missing customer row; invalid typed values are reported rather than coerced.
- T03: eight unique source records, first ordinals retained, per-record dispositions, and `raw = exact_duplicates + candidates + pending_review` for this review-required candidate.
- V3 sales v2: 8 clean candidates, amount sum 370. Customer fixture: 3 independent valid rows.
- The first test run had five failures. The malformed single-column test was incorrect; the storage implementation used Windows hard links denied by this host; Windows symlink creation lacked the required privilege; and one error-message assertion did not match. The input test was corrected, raw publication now uses an atomic same-directory rename, the symlink guard test simulates the detected filesystem state, and the size message was made explicit. The final 18-test run passed.
- The sandbox does not permit creating a real symlink in pytest, so symlink behavior is unit-tested via a simulated `Path.is_symlink()` result. Full path-traversal and upload-stream tests are pending the HTTP API.
- The repo has Python and npm lockfiles. Python package vulnerability scanning, production frontend build, frontend typecheck/lint, live HTTP health, browser testing, database migrations, and security review are not yet complete.
- No model was invoked. No Iceberg table was published by this phase. A candidate file is not a publication.

## Next implementation gate

Integrate the engine behind the loopback-only authenticated API with streaming upload limits, SQLite dataset/run records, migrations, an independent worker, and real Iceberg publication/reconciliation. Keep the pending-review disposition authoritative until a durable approval decision is implemented. Re-run T01–T03 through actual HTTP and worker paths before treating the entire product slice as complete.
