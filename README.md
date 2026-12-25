# VeriForge AI

**Reliable data. Verified changes.**

VeriForge AI is a local-first data reliability workspace. It cleans datasets, coordinates AI-assisted remediation with human approval, and publishes verified data to Apache Iceberg.

## Why I built this

I built VeriForge AI using OpenAI Codex Desktop for the **OLake | Build With Codex** community challenge, shared through the Apache Iceberg Meetup HYD community. The challenge encouraged participants to implement and test a practical coding task. I expanded the suggested CSV-cleaning exercise into a local data reliability application with automated pipelines, AI-assisted remediation, human approvals and real Apache Iceberg snapshots.

The submission deadline is 27 December 2026, 11:59 PM IST. The meetup is scheduled separately for 16 January 2027 in Hyderabad. Attendance is not required for submission. This is an independent participant project, not an official OLake, OpenAI or Google product. Submission and reward eligibility are subject to organizer verification. Event details come from the invitation supplied by the maintainer. [OpenAI Codex](https://openai.com/codex/)

## See it running

![VeriForge AI overview with synthetic dataset and run information](docs/portfolio/current/overview-desktop.png)

[Approval inbox](docs/portfolio/current/approval-pending-desktop.png) · [Data quality](docs/portfolio/current/quality-desktop.png) · [Lakehouse explorer](docs/portfolio/current/lakehouse-desktop.png) · [Screenshot inventory](docs/portfolio/current/README.md)

[Final acceptance evidence](docs/evidence/final-migration.md) · [Manual walkthrough](docs/runbooks/manual-handover.md)

## What it does

- **Data processing** registers CSV and flat JSON sources, retains original bytes, profiles data, removes exact duplicates, flags missing values, validates contracts and reconciles row dispositions.
- **AI and governance** runs investigator, remediator and reporter roles with typed outputs. A deterministic policy controls which changes need review. Operators can approve, edit or reject proposals. Independent verification checks output before publication.
- **Lakehouse** publishes physical Silver Iceberg tables and physical Gold sales aggregates. The explorer shows snapshot history and Silver-to-Gold lineage. Other contract shapes can publish Silver.
- **Reliability** uses a persistent queue, schedules, watched-folder intake, SQLite checkpoints, publication reconciliation and local backup and restore. Workers resume eligible work after restart.

## Run locally on Windows

Prerequisites are Python 3.11 and Node.js 20.9 or newer with npm. The setup script installs locked dependencies into project-local environments. Docker is unnecessary.

```powershell
.\scripts\setup.ps1
.\scripts\start-dev.ps1
```

Open [http://127.0.0.1:3000](http://127.0.0.1:3000). Read the operator bootstrap secret privately with `Get-Content -Raw .\var\bootstrap.secret`. Keep it out of screenshots and source control. Startup creates a workspace-owned runtime directory and refuses unmarked or foreign state. The API is at [http://127.0.0.1:8000](http://127.0.0.1:8000) and [OpenAPI](http://127.0.0.1:8000/openapi.json).

### Load the guided sample into the running workspace

Fresh installations start empty. In another terminal at the project root, opt in with

```powershell
backend\.venv\Scripts\python.exe -m veriforge.guided_demo --step start
```

Open **Approval inbox**, review the proposed quarantine of the missing customer row, enter a reason and approve it. Wait for the first run to succeed, then run

```powershell
backend\.venv\Scripts\python.exe -m veriforge.guided_demo --step finish
```

The second version publishes in the background. Open **Lakehouse** to compare the real Silver and Gold snapshots. Repeating either command reuses matching runs. See the [manual walkthrough](docs/runbooks/manual-handover.md).

```powershell
.\scripts\stop-dev.ps1
```

Run the synthetic demonstration without a model service

```powershell
backend\.venv\Scripts\python.exe -m veriforge.demo --provider rules --summary
```

For a screenshot-ready summary with actual command exit codes and selected test results, run

```powershell
backend\.venv\Scripts\python.exe -m veriforge.challenge
```

The rules provider is deterministic and does not perform model inference. For optional local inference, install Ollama separately and start it with cloud access disabled. In a PowerShell window

```powershell
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_MODELS = Join-Path (Get-Location) 'var\models'
ollama serve
```

In a second window, use an already installed model or obtain the model separately if desired

```powershell
$env:VERIFORGE_AGENT_PROVIDER = 'ollama'
$env:VERIFORGE_OLLAMA_MODEL = 'qwen2.5:0.5b'
$env:VERIFORGE_AGENT_TIMEOUT_SECONDS = '60'
.\scripts\start-dev.ps1
```

Provider failures are recorded and can use the clearly labeled deterministic fallback. See [runtime evidence](docs/evidence/runtime-release.md) for historical real-model results.

## Example results

The synthetic sales demonstration processes two versions. Missing-value and quarantine counts can refer to the same row.

| Version | Input | Exact duplicates removed | Missing rows flagged | Quarantined | Verified Silver rows | Sales total |
|---|---:|---:|---:|---:|---:|---:|
| v1 | 10 | 2 | 1 | 1 | 7 | 280.00 |
| v2 | 8 | 0 | 0 | 0 | 8 | 370.00 |

The command queries actual Iceberg snapshots and prints their IDs, Gold lineage and totals. See [fresh demo and release evidence](docs/evidence/rebrand-release.md) for execution details. Snapshot IDs change on each run.

## How it fits together

```mermaid
flowchart LR
  U[Operator] --> UI[Next.js workspace]
  UI --> API[FastAPI]
  API --> Raw[Immutable source files]
  API --> DB[(SQLite jobs and audit)]
  W[Worker and scheduler] --> DB
  W --> Raw
  W --> Q[Deterministic quality checks]
  Q --> A[Investigator, remediator, reporter]
  A --> CP[(LangGraph SQLite checkpoints)]
  A --> P[Policy and human approval]
  P --> V[Independent verification]
  V --> S[Silver Iceberg]
  S --> G[Sales Gold Iceberg]
  S --> API
  G --> API
```

The investigator describes issues, the remediator proposes typed operations and the reporter summarizes verified evidence. Policy and independent checks authorize writes. Scheduling and the worker operate from durable local state. A publication ledger reconciles catalog commits after interruption.

The stack uses FastAPI, DuckDB, PyArrow, PyIceberg, LangGraph, SQLite, Next.js, TypeScript and Tailwind CSS. Backend and frontend dependencies are locked in [uv.lock](backend/uv.lock) and [package-lock.json](frontend/package-lock.json).

## Tests

```powershell
backend\.venv\Scripts\python.exe -m ruff check backend tests scripts
backend\.venv\Scripts\python.exe -m ruff format --check backend tests scripts
backend\.venv\Scripts\python.exe -m pytest tests -q
Push-Location frontend
npm run lint
npm run build
npm run typecheck
npm run test:e2e
Pop-Location
```

See the [release evidence](docs/evidence/rebrand-release.md) for actual results, test exclusions and warnings. The provider-outage test is opt-in and uses a closed loopback endpoint

```powershell
Push-Location frontend
$env:VERIFORGE_E2E_PROVIDER_OUTAGE = '1'
npm run test:e2e -- e2e/provider-outage.spec.ts
Remove-Item Env:\VERIFORGE_E2E_PROVIDER_OUTAGE
Pop-Location
```

## Documentation

- [Final project closure audit](docs/evidence/project-closure.md) and [current acceptance evidence](docs/evidence/final-migration.md)

- [Architecture and publication sequence](docs/architecture-as-built.md)
- [Implementation contracts](IMPLEMENTATION_CONTRACTS.md) and [V3 specification](V3_ENGINEERING_SPEC.md)
- [API reference](docs/api.md), [OpenAPI schema](docs/interfaces/openapi.json) and [database reference](docs/database.md)
- [Architecture decisions](docs/adr/) and [technical elements](docs/components/release-elements.md)
- [Manual handover and feature walkthrough](docs/runbooks/manual-handover.md), [local development](docs/runbooks/local-development.md) and [backup and restore](docs/runbooks/backup-restore.md)
- [Final handover verification](docs/evidence/final-handover.md)
- [Requirement ledger](AUDIT_TRACEABILITY.md), [release evidence](docs/evidence/rebrand-release.md) and [historical release evidence](docs/evidence/final-release.md)
- [Branding exceptions](docs/branding.md), [event notes](docs/event.md), [release notes](docs/release-notes.md) and [changelog](CHANGELOG.md)

## Boundaries and limitations

This is a local synthetic-data MVP. Services bind to loopback. Keep bootstrap secrets, uploads, databases and model files out of Git. Gold supports the documented sales contract shape. Restore requires the original absolute data-root path. Sustained capacity, remote CI and production deployment remain unverified. The historical security assessment was NOT_TESTED; see the release evidence for the current scope. This project is not ready for public deployment.

The [migration notes](docs/branding.md) explain the narrowly scoped historical checkpoint, catalog and configuration compatibility identifiers.

## Attribution and license

Built with the open-source projects listed in the lockfiles and [dependency inventory](docs/dependency-inventory.md). Their licenses remain with their respective authors. The target repository contains the [Apache License 2.0 text](LICENSE), preserved here. Its appendix retains the standard copyright placeholders. ETL Genie source and UI were not incorporated.
