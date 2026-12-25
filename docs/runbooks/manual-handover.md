# Manual VeriForge AI walkthrough

## Open and start

Open the standalone `VeriForge-AI` folder as a local project in Codex Desktop or Google Antigravity. Use the same folder and a PowerShell terminal in either editor. Antigravity's desktop interface has not been independently verified. Install Python 3.11, Node.js 20.9 or newer with npm, and Git with SHA-256 support.

```powershell
.\scripts\setup.ps1
.\scripts\start-dev.ps1
```

The startup output identifies the workspace and runtime directory. Open http://127.0.0.1:3000. The API is at http://127.0.0.1:8000/docs. Fresh state is empty until you choose to load data. Startup refuses foreign or unmarked state. Stop services with `.\scripts\stop-dev.ps1`.

## Sign in privately

In a private terminal, run the following and keep the value out of screenshots, chat and source control.

```powershell
Get-Content -Raw .\var\bootstrap.secret
```

Open **Operator sign in**, enter the value in **Bootstrap secret**, and select **Open operator session**. Sign in again after a full page reload to enable mutations.

## Guided synthetic workflow

With the services running, use a second terminal at the project root.

```powershell
backend\.venv\Scripts\python.exe -m veriforge.guided_demo --step start
```

This registers the synthetic sales contract, uploads version 1 and queues a real run. Open **Approval inbox**, inspect the missing-customer quarantine proposal and its impact, enter a reason, and select **Approve proposal**. Editing or rejecting the proposal is also available. An edited revision needs a new decision. Wait for the run to show **SUCCEEDED**.

```powershell
backend\.venv\Scripts\python.exe -m veriforge.guided_demo --step finish
```

Version 2 runs in the background. Repeating the commands reuses matching runs. The expected verified totals are 280.00 for version 1 and 370.00 for version 2.

## Explore the screens

1. **Overview** shows registered datasets, active and completed runs, and pending decisions.
2. **Data sources** lists registered datasets. Open a dataset to inspect its contract, upload a CSV or JSON file, and configure its schedule. For manual registration, paste `tests\fixtures\sales_contract.json` into the contract field and upload `tests\fixtures\sales_v1.csv`, then `sales_v2.csv`.
3. **Pipeline runs** shows status and allows filtering. Open a run for counts, events and the execution report.
4. **Approval inbox** shows pending revisions, impact and permitted operations. Enter a reason to approve, reject or submit an edited revision.
5. **Data quality** displays the selected run's profile, violations and verification. Preview or export verified rows when available.
6. **Agent operations** shows actual investigator, remediator and reporter provenance. Rules mode performs no model inference.
7. **Lakehouse** shows Silver and physical Gold snapshots, lineage and comparisons. Select two versions to compare their counts.
8. **Audit events** shows recorded actions and correlation IDs.
9. **Settings** shows local service and provider health. A configured provider alone does not establish successful inference.

The sales fixture has 10 input rows, 2 exact duplicates and 1 missing customer row. After approval, 7 rows publish. The second fixture has 8 verified rows. For another dataset, use `tests\fixtures\customers_contract.json` and `customers.csv`. Gold supports the documented sales contract shape.

## Isolated demonstration and checks

```powershell
backend\.venv\Scripts\python.exe -m veriforge.demo --provider rules --summary
backend\.venv\Scripts\python.exe -m pytest -q
```

The isolated demonstration creates its own state under `var\demos` and does not populate the running workspace. The guided workflow above populates the actual application. Optional local Ollama configuration is in the [local development runbook](local-development.md). Stop the development services before running browser tests, which start their own services.
