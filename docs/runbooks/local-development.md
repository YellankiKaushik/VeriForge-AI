# Local development runbook

## Install dependencies

In PowerShell at the project root, use the project setup script. It installs locked Python and frontend dependencies into local environments.

```powershell
.\scripts\setup.ps1
```

If package installation is restricted by the host, keep working with the existing environment and record the exact blocker. Do not expose a network service to work around a local restriction.

## Start and use VeriForge AI

```powershell
.\scripts\start-dev.ps1
```

Open `http://127.0.0.1:3000` and read the first start bootstrap secret from `var\bootstrap.secret` locally. Register the sample sales contract, upload a fixture or synthetic CSV, queue a run, inspect its report, review any pending proposal, and verify the lakehouse snapshot.

The API and logs are available locally at port 8000 and `var\logs\`. `var\runtime\worker-heartbeat.json` records the most recent worker heartbeat and current activity. Runs in `QUEUED`, `RUNNING`, `WAITING_APPROVAL`, `PUBLISHING`, and `RECOVERY_REQUIRED` are durable application states.

## Optional local provider

Set `VERIFORGE_AGENT_PROVIDER=ollama`, `VERIFORGE_OLLAMA_MODEL=<installed local model>`, and `OLLAMA_NO_CLOUD=1` in the environment inherited by the API and worker before startup. The default provider is `rules`. The two modes appear distinctly in run provenance. No remote provider is selected automatically.

To use watched folders, configure `VERIFORGE_WATCHED_FOLDERS` as a JSON object that maps each dataset UUID to an absolute local folder. The worker checks for stable files periodically. Enable or disable interval schedules through the Data Sources page or the schedule API. Both paths use the same durable job admission and duplicate prevention logic.

## Stop services

```powershell
.\scripts\stop-dev.ps1
```

The stop command signals the worker to finish active jobs, then stops the services started by the matching local process record. If a worker is still processing after the configured wait, leave the services running and inspect the worker log and run state before trying again.

## Test and diagnose

Run the full test commands in `README.md`. The standalone provider check command is:

```powershell
backend\.venv\Scripts\python.exe scripts\check-local-model.py --model <installed-model>
```

This command makes actual local model calls. Only run it when the named local provider is installed and available. Its output records the provider outcome and must not be described as a benchmark.

For publication ambiguity, do not retry a write based only on the run state. Inspect its publication record, operation ID and real catalog snapshot ancestry. The publisher records uncertain state as `RECOVERY_REQUIRED` to require review. Follow the [backup and restore runbook](backup-restore.md) for the verified local recovery procedure.
