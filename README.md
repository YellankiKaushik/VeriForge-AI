# LakeGuard AI

LakeGuard AI is a local, human governed DataOps and Apache Iceberg lakehouse application. It accepts CSV and flat JSON, preserves source bytes, checks data contracts, removes exact duplicates, and pauses for operator review when required. The worker independently verifies approved output before publishing physical Silver and sales Gold tables.

## Working application

![Overview with synthetic run metrics](docs/portfolio/overview.png)

![Lakehouse snapshot history and Gold lineage](docs/portfolio/lakehouse.png)

![Pending approval in the control center](docs/portfolio/approvals.png)

Screenshots were captured from the running local application with synthetic data. See [browser evidence](docs/evidence/accessibility.md).

## Architecture

```mermaid
flowchart LR
  UI[Next.js control center] --> API[FastAPI]
  API --> DB[(Operational SQLite)]
  API --> Raw[Immutable source files]
  Worker[Worker and scheduler] --> DB
  Worker --> Raw
  Worker --> Graph[LangGraph roles and approvals]
  Graph --> CP[(SQLite checkpoints)]
  Graph --> Model[Rules or local model]
  Worker --> Verify[Independent verification]
  Verify --> Silver[Silver Iceberg]
  Silver --> Gold[Sales Gold Iceberg]
```

The investigator, remediator and reporter return typed proposals and reports. Human approval binds the proposed revision to its inputs. Deterministic checks and the publication ledger govern writes. [Full diagrams and recovery sequence](docs/architecture-as-built.md).

## Current implementation

The Windows development baseline uses Python 3.11, FastAPI, DuckDB, PyArrow, PyIceberg 0.12.0, SQLite, LangGraph, Next.js and TypeScript. Backend and frontend packages have lockfiles. The runtime defaults to explicit deterministic rules. A local Ollama provider is implemented and has completed a real three role model workflow with the synthetic acceptance data. Other OpenAI compatible local endpoints have an adapter test using a local test double. This project does not require Docker.

The integrated implementation includes dataset registration, CSV and JSON uploads, run queue and history, approval review with edit and rejection, durable graph checkpoints, scheduled runs, watched folder intake, reports and export, real Iceberg snapshot history and comparison, an operator dashboard, quality and agent views, and local start and stop scripts. The current release evidence and limitations are in [integration evidence](docs/evidence/integration.md). The requirement by requirement status is in [AUDIT_TRACEABILITY.md](AUDIT_TRACEABILITY.md).

## Windows setup

Use Node.js 20.9 or newer and Python 3.11. The setup script creates the project Python environment, syncs the locked packages and installs the locked frontend packages.

```powershell
.\scripts\setup.ps1
```

Start the API, background worker and web app on loopback. The first start creates `var\bootstrap.secret`. Read it locally on the sign in page. Keep the value out of chat, source control and screenshots.

```powershell
.\scripts\start-dev.ps1
```

Open [http://127.0.0.1:3000](http://127.0.0.1:3000). The API is at [http://127.0.0.1:8000](http://127.0.0.1:8000), with [OpenAPI](http://127.0.0.1:8000/openapi.json). Stop the local services after the worker finishes its current job.

```powershell
.\scripts\stop-dev.ps1
```

Project state, SQLite databases, uploaded files, warehouse and reports are kept under ignored `var\`. Use the [backup and restore runbook](docs/runbooks/backup-restore.md). Iceberg restoration requires the original data-root path.

## Optional local Ollama model

Install Ollama separately. LakeGuard does not call a cloud model automatically. Start the local Ollama server with cloud disabled in one PowerShell window.

```powershell
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_MODELS = Join-Path (Get-Location) 'var\models'
ollama serve
```

In a second PowerShell window, pull the selected model once, set the LakeGuard provider variables in that same window and start the app. Model files are kept under the ignored repository `var\models` folder.

```powershell
ollama pull qwen2.5:0.5b
$env:LAKEGUARD_AGENT_PROVIDER = 'ollama'
$env:LAKEGUARD_OLLAMA_MODEL = 'qwen2.5:0.5b'
$env:LAKEGUARD_AGENT_TIMEOUT_SECONDS = '60'
.\scripts\start-dev.ps1
```

A real provider run shows the provider, model and role outcome in the run report. An unavailable provider is clearly recorded and does not turn a rules result into a model result.

## Tests and demonstration

From the repository root, with the setup environments installed:

```powershell
backend\.venv\Scripts\python.exe -m ruff check backend tests scripts\check-local-model.py
backend\.venv\Scripts\python.exe -m ruff format --check backend tests scripts\check-local-model.py
backend\.venv\Scripts\python.exe -m pytest tests -q
Push-Location frontend
npm run lint
npm run typecheck
npm run build
npm run test:e2e
Pop-Location
```

The provider-outage UI workflow is opt-in because it intentionally points the model client to an unavailable loopback port:

```powershell
Push-Location frontend
$env:LAKEGUARD_E2E_PROVIDER_OUTAGE = '1'
npm run test:e2e -- e2e/provider-outage.spec.ts
Pop-Location
```

Run the integrated synthetic dataset, governance and Iceberg demonstration using the deterministic provider.

```powershell
backend\.venv\Scripts\python.exe -m lakeguard.demo --provider rules --summary
```

For the actual local model, set `LAKEGUARD_AGENT_TIMEOUT_SECONDS` to `60` and use the installed local model name, as shown in the evidence report. The demo writes full output under ignored `var\demos\`. The browser test uses an isolated database and catalog under ignored `var\e2e\`. To save an actual browser screenshot, set `$env:LAKEGUARD_CAPTURE_SCREENSHOTS = '1'` before `npm run test:e2e`.

## Architecture and status

The [requirement ledger](AUDIT_TRACEABILITY.md), [release report](docs/evidence/final-release.md), [technical plan](docs/plan/implementation-plan.md), and [architecture decisions](docs/adr/) record the verified scope. Gold currently supports the sales contract shape. Cloud operation, OLake and distributed deployment remain future work. Local measurements cover synthetic workloads and restoration at the recorded path. Production readiness is outside this release.

## Attribution and license

LakeGuard uses FastAPI, PyIceberg, DuckDB, PyArrow, LangGraph, SQLite, Next.js, React, Tailwind CSS and other dependencies listed in [Python locks](backend/uv.lock) and [npm locks](frontend/package-lock.json). Each dependency retains its own license. No project license has been declared. ETL Genie source and UI were not incorporated.
