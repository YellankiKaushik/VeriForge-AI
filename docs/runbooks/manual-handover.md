# Manual release handover

## Open the verified workspace

From the original project folder in PowerShell, run

```powershell
Resolve-Path .\.tooling\veriforge-handover
Set-Location .\.tooling\veriforge-handover
git status --short --branch
git rev-parse HEAD
git remote -v
```

Use the resolved **veriforge-handover** folder as the project root in both editors. This is the SHA-256 Git worktree prepared for the target repository. The outer project and the older release worktree remain available for local history. The handover branch is the one intended for review and a future approved push.

In Codex Desktop, open a local project and select that folder. In Google Antigravity, open a local workspace or project for the same folder and use the integrated terminal in the editor. The [Google setup guide](https://codelabs.developers.google.com/getting-started-google-antigravity) describes opening the IDE and local projects. The [Codex projects guide](https://developers.openai.com/docs/projects) describes local project folders. Choose local editing when offered a worktree option so both editors see the same files. Keep normal permission prompts enabled. Avoid editing the same file in both editors at once.

The application uses ordinary PowerShell commands and does not depend on either editor's agent service. Local terminal execution was verified. The Antigravity desktop application itself was not launched or signed in during this handover.

## Install and start

Use Windows PowerShell with Python 3.11 installed in a location recognized by `scripts/setup.ps1`, Node.js 20.9 or newer with npm, and Git supporting SHA-256 repositories. The setup script downloads locked dependencies into the project. No Docker or model service is required. Run from the handover folder

```powershell
.\scripts\setup.ps1
.\scripts\start-dev.ps1
Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8000/health/live
```

Open http://127.0.0.1:3000. The API reference is at http://127.0.0.1:8000/docs. Both services bind to loopback. Run only one copy at a time. If a port is already occupied, identify its owner before stopping anything. If execution is blocked by organizational policy, use the approved local support process.

## Sign in

After startup, read `var\bootstrap.secret` locally in a private terminal

```powershell
Get-Content -Raw .\var\bootstrap.secret
```

Open **Operator sign in**, enter the secret in **Bootstrap secret**, and select **Open operator session**. Keep the value out of chat, source control and screenshots. If the page is fully reloaded, sign in again to enable mutations because the CSRF token is held in memory. Sign out using the workspace header when finished.

## Walk through the workspace

1. **Overview** shows real registered datasets, active and completed runs, recent activity and pending decisions. Use **Manage data sources** to open the catalog.
2. **Data sources** contains the registration form. Enter `Synthetic sales` as the dataset name. Copy the contents of `tests\fixtures\sales_contract.json` into **Contract JSON** and select **Register dataset**. Open the new dataset.
3. **Dataset detail** shows the contract, recurring ingestion and verified snapshots. Choose `tests\fixtures\sales_v1.csv` in the file picker and select **Upload and queue run**. The worker processes it in the background.
4. **Pipeline runs** shows status and dataset. Filter loaded runs by status and open the run ID for counts, event timeline and the execution report. A queued run can be cancelled before a worker claims it.
5. **Approval inbox** shows the pending proposal revision and dry-run impact. Enter a decision reason. Approve to resume, reject to stop the proposed change, or expand **Edit typed operations** and submit a new revision for review. Edits require a new approval. Do not approve unfamiliar operations.
6. **Data quality** lets you choose a run and inspect counts, missing values, violations and verification. After publication, use **Preview rows** or **Export CSV**. Treat exported spreadsheet cells as untrusted data.
7. **Agent operations** shows investigator, remediator and reporter records, including provider provenance and fallback outcomes. Rules mode performs no model inference. A configured model is not proof of successful inference.
8. **Lakehouse** shows committed Silver snapshot IDs and physical sales Gold snapshots with Silver lineage. Select the sales dataset and compare two versions after publishing the second one. Review the row counts and totals.
9. Return to the dataset and upload `tests\fixtures\sales_v2.csv`. This clean version should publish without the missing-customer review. Sales v1 starts with 10 rows, 2 duplicates and 1 missing row. After approval, 7 rows total 280.00. Sales v2 has 8 rows totaling 370.00.
10. **Audit events** shows recorded actions and correlation IDs. Expand event details where available. **Settings & health** shows local readiness, worker state and configured provider. Readiness does not make a model call.
11. For recurring processing, open the dataset, enable **Enable schedule**, enter an interval of at least 60 seconds and select **Save schedule**. Disable it the same way when finished. For watched folders, configure `LAKEGUARD_WATCHED_FOLDERS` before startup as a JSON object mapping a dataset ID to an absolute local folder. See the [local runbook](local-development.md).
12. To try another dataset, register a new name with `tests\fixtures\customers_contract.json` and upload `tests\fixtures\customers.csv`. Gold sales aggregation applies to the supported sales contract shape. Other contracts can publish Silver.

## Optional local model

The default rules provider is sufficient for the walkthrough. If you already have a trusted local Ollama installation and model, stop VeriForge first. Start Ollama separately with cloud access disabled, then set the model in the terminal used to start VeriForge

```powershell
$env:OLLAMA_NO_CLOUD = '1'
ollama serve
```

In another PowerShell terminal at the handover root, replace the model value with an installed local model name

```powershell
$env:LAKEGUARD_AGENT_PROVIDER = 'ollama'
$env:LAKEGUARD_OLLAMA_MODEL = '<installed-local-model>'
.\scripts\start-dev.ps1
```

The worker must inherit these settings. Inspect the recorded role outcomes in **Agent operations**. Stop the services and remove the two environment variables from that terminal to return to rules mode. No model download or inference is required for the standard tests.

## Run the deterministic demonstration

From a separate terminal in the handover folder

```powershell
backend\.venv\Scripts\python.exe -m lakeguard.demo --provider rules --summary
Write-Output "Exit code $LASTEXITCODE"
```

The demo creates isolated synthetic state and prints actual snapshot IDs and totals. It does not require the running UI or an LLM. Capture the actual Codex prompt and result with the visible date and time for the challenge, keeping secrets out of view. See [challenge handoff](../evidence/challenge-handoff.md).

## Verify and stop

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
.\scripts\stop-dev.ps1
```

Browser tests use installed Chrome and start their own loopback services. Stop the development services before running them. The stop script waits for the worker to finish active work. If it reports a timeout, inspect `var\logs` and the run state before retrying.

## Review before pushing

```powershell
git status --short --branch
git rev-parse HEAD
git ls-remote origin refs/heads/main
git rev-list --left-right --count origin/main...HEAD
backend\.venv\Scripts\python.exe scripts\check-release-privacy.py --commit-range origin/main..HEAD
```

The prepared commit uses a generic local release identity to avoid publishing a personal email. Existing remote history is unchanged. Review the diff and confirm the remote still matches the recorded base before using the proposed push command in the [final acceptance report](../evidence/final-handover.md). No push was performed.
