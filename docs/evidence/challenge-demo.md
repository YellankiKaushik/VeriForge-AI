# Challenge demo evidence

**Demo command completed:** 2026-12-24 22:34:37 +05:30 (India Standard Time)

**Terminal summary printed:** 2026-12-24 22:37:38 +05:30

**Baseline commit:** `a02ee37f270888fd43d8fe1baeb5ed083245c20f`

**Working tree at baseline:** clean

**Data:** synthetic sales fixtures only

**Provider for this demo:** deterministic `rules`; this was not model inference

## Actual command and result

From the repository root:

```powershell
backend\.venv\Scripts\python.exe -m lakeguard.demo --provider rules
```

**Exit code:** 0. The demo report is ignored local output at `var/demos/ecca88c0-85b8-4314-98c4-0742defb7b05/demo-report.json`.

| Fixture | Raw rows | Exact duplicates removed | Missing cells flagged | Quarantined rows | Verified output | Verified amount sum | Snapshot |
|---|---:|---:|---|---:|---:|---:|---|
| Sales v1 | 10 | 2 | 1 (`customer_id`) | 1 | 7 | 280.00 | `5677296488665392086` |
| Sales v2 | 8 | 0 | 0 | 0 | 8 | 370.00 | `9124453393477074788` |

The v1 quarantine CSV contains one row with an empty `customer_id` and reason `REQUIRED`. The v1 verification result is `VERIFIED`. The v2 verification result is also `VERIFIED`.

## Real Iceberg history and queries

The demo read these identifiers from its local PyIceberg catalog:

| Snapshot ID | Operation | Rows | Current |
|---|---|---:|---|
| `5677296488665392086` | v1 append | 7 | no |
| `3481893658668908047` | v2 overwrite delete step | 0 | no |
| `9124453393477074788` | v2 overwrite append step | 8 | yes |

The historical scan of the v1 snapshot returned 7 rows totaling `280.00`. The current v2 scan returned 8 rows totaling `370.00`.

## Automated checks already verified on this baseline

From `backend/`:

```powershell
.\.venv\Scripts\python.exe -m ruff check . ..\tests ..\scripts\check-local-model.py
.\.venv\Scripts\python.exe -m ruff format --check . ..\tests ..\scripts\check-local-model.py
.\.venv\Scripts\python.exe -m pytest ..\tests -q --tb=short
```

All three commands exited 0. The backend suite reported **68 passed in 30.29 seconds** with seven PyIceberg `Delete operation did not match any records` warnings during empty-table initialization. The standard browser workflow reported 1 passed and 1 opt-in test skipped; the provider-outage browser workflow reported 1 passed. These are existing baseline test results, not test runs performed by the demo command.

## Terminal summary

This summary was printed from the generated demo JSON and operational SQLite database; no values were manually inserted into the application output.

```text
LAKEGUARD AI | Synthetic sales demo | deterministic rules mode
Timestamp: 2026-12-24T22:37:38+05:30 | baseline commit: a02ee37
Sales v1: raw 10 | exact duplicates removed 2 | missing 1 (amount=0, customer_id=1, order_id=0) | quarantined 1 | verified output 7 | snapshot 5677296488665392086 | amount sum 280.00
Sales v2: raw 8 | exact duplicates removed 0 | missing 0 (amount=0, customer_id=0, order_id=0) | quarantined 0 | verified output 8 | snapshot 9124453393477074788 | amount sum 370.00
Snapshot history:
  append: 5677296488665392086 | rows 7 | current False
  delete: 3481893658668908047 | rows 0 | current False
  append: 9124453393477074788 | rows 8 | current True
Historical query: 7 rows, amount sum 280.00
Current query:    8 rows, amount sum 370.00
Automated checks: backend 68 passed (exit 0); standard browser 1 passed/1 skipped; provider-outage browser 1 passed (both exit 0).
```

The output above is ready to show alongside the actual Codex prompt for screenshot capture. No screenshot was generated, altered, or digitally reconstructed.

## Refreshed release demonstration

On 2026-12-25 at 10:34:56 IST, the release tree ran `backend\.venv\Scripts\python.exe -m lakeguard.demo --provider rules --summary` from the repository root. It exited 0 in 4.04 seconds. This run used the deterministic rules provider and actual local Silver and Gold Iceberg tables.

| Fixture | Raw | Duplicates removed | Missing rows | Quarantined | Silver rows | Silver snapshot | Gold snapshot | Amount |
|---|---:|---:|---:|---:|---:|---|---|---:|
| Sales v1 | 10 | 2 | 1 | 1 | 7 | `6391722056085046149` | `6040062112870494207` | 280.00 |
| Sales v2 | 8 | 0 | 0 | 0 | 8 | `500433043777313627` | `4457062624238807823` | 370.00 |

The program queried the v1 Silver snapshot for seven rows totaling 280.00 and the current Silver snapshot for eight rows totaling 370.00. The terminal summary was generated from the run report and SQLite state. The warning about an unmatched delete on a newly created empty Iceberg table was emitted by PyIceberg and is documented in [dependency notes](dependency-notes.md).

## Submission capture summary

The latest actual run completed at 2026-12-25 11:00:10 IST. The compact terminal-ready output, including actual Silver and Gold snapshot IDs and the permitted regression results, is stored in [submission-summary.txt](submission-summary.txt). The run exited 0 in 4.17 seconds. It used the rules provider, not model inference.
