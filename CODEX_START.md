# Start VeriForge AI

Open this standalone repository in Codex Desktop or another local editor. Read [AGENTS.md](AGENTS.md), the [as-built architecture](docs/architecture-as-built.md), [compatibility notes](docs/branding.md) and [manual walkthrough](docs/runbooks/manual-handover.md) before changing code. The V3 engineering specification and earlier design contracts remain historical design inputs. The implementation and test evidence establish current behavior.

```powershell
.\scripts\setup.ps1
.\scripts\start-dev.ps1
```

Open http://127.0.0.1:3000 and read the local bootstrap secret privately from `var\bootstrap.secret`. For the guided sample, run `python -m veriforge.guided_demo --step start` with the project virtual environment, review the pending approval in the UI, then run it with `--step finish`.

Run `backend\.venv\Scripts\python.exe -m veriforge.challenge` for the isolated deterministic demonstration and selected tests. Stop services with `.\scripts\stop-dev.ps1`. Keep secrets, runtime data and personal paths out of commits and screenshots.
