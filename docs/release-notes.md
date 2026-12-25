# VeriForge AI local MVP release notes

VeriForge AI runs on one machine with a FastAPI service, background worker, Next.js control center and local SQLite and Iceberg stores. Synthetic sales data demonstrates approval, historical Silver and Gold snapshots, and verified totals. Previously developed as LakeGuard AI, the application retains compatible internal identifiers and historical evidence.

The current release refreshes the original visual identity and operator workspace. See the [rebrand verification](evidence/rebrand-release.md) for the tested scope and remaining limits.

Start and stop the application using `scripts/start-dev.ps1` and `scripts/stop-dev.ps1`. See the [README](../README.md) for setup and model configuration. Use the [backup runbook](runbooks/backup-restore.md) before changing local state.

Gold aggregation currently supports sales contracts. Restore requires the original absolute data path. Active jobs drain on shutdown; cancellation is available before a worker claims a job. Remote CI execution and production deployment have not been verified. The [release report](evidence/final-release.md) records test scope and remaining gaps.
