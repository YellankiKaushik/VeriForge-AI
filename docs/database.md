# Local state and database layout

The application uses an operational SQLite database at `var/operational.sqlite` by default. Alembic migrations under `backend/migrations/versions/` advance it through `0005_gold_publications.py`. The frontend never opens the SQLite databases. [Physical DDL](database-schema.sql) is generated from a migrated database using `scripts/export-reference.py`.

| Table | Role |
|---|---|
| `datasets`, `contracts` | Registered datasets and immutable contract versions. |
| `uploads` | Source content hash, size, format and root relative path. |
| `runs`, `jobs`, `run_events` | Durable execution state, queue attempts and ordered lifecycle events. |
| `proposals`, `approvals`, `resume_intents` | Versioned human decisions and workflow continuation intent. |
| `publications` | Candidate and snapshot commit evidence for reconciliation. |
| `gold_publications` | Separate durable intent and snapshot evidence for Gold. |
| `schedules` | Enabled interval, next due time and last scheduled input. |
| `audit_events` | Persistent operator and worker event records. |
| `idempotency_keys`, `sessions` | Durable mutation replay response and local operator session state. |

The SQL Iceberg catalog is stored at `var/catalog/catalog.sqlite`; table data and metadata use `var/warehouse/`. LangGraph checkpoints are stored separately at `var/checkpoints/agents.sqlite`. Raw uploads and generated artifacts live under `var/inbox-raw/` and `var/artifacts/`. Runtime heartbeat, lock and stop request files live under `var/runtime/`.

All these paths are local runtime data and ignored by Git. Database table definitions and column types are in `backend/veriforge/persistence/models.py`, with schema changes in `backend/migrations/versions/`. Follow the [verified backup and restore runbook](runbooks/backup-restore.md) with writers stopped.
