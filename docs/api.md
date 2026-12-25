# VeriForge AI local API

FastAPI serves the local operator API on `127.0.0.1:8000`. Its current OpenAPI schema is generated from the implemented routes and typed models.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health/live` | Process liveness. |
| GET | `/health/ready` | Readiness summary. |
| POST, DELETE | `/api/v1/session` | Open or close the local operator session. |
| POST | `/api/v1/datasets` | Register a dataset and contract. |
| GET | `/api/v1/datasets` | List registered datasets. |
| GET | `/api/v1/datasets/{dataset_id}` | Read dataset and active contract. |
| POST | `/api/v1/datasets/{dataset_id}/uploads` | Store a CSV or JSON source upload. |
| PUT | `/api/v1/datasets/{dataset_id}/schedule` | Enable or disable a persisted interval schedule. |
| POST | `/api/v1/datasets/{dataset_id}/runs` | Admit a run for a registered upload. |
| GET | `/api/v1/runs` | List run states. |
| GET | `/api/v1/runs/{run_id}` | Read one run. |
| POST | `/api/v1/runs/{run_id}/cancel` | Cancel an unclaimed queued or retrying run. |
| GET | `/api/v1/runs/{run_id}/events` | Read run lifecycle events. |
| GET | `/api/v1/runs/{run_id}/report` | Read quality, verification and agent execution evidence. |
| GET | `/api/v1/approvals` | List approval proposals. |
| POST | `/api/v1/approvals/{approval_id}/decision` | Approve, reject or submit an edited proposal revision. |
| GET | `/api/v1/datasets/{dataset_id}/snapshots` | Read verified Iceberg snapshot history. |
| GET | `/api/v1/datasets/{dataset_id}/gold` | Read physical sales Gold versions and Silver lineage. |
| GET | `/api/v1/datasets/{dataset_id}/compare` | Compare historical row counts. |
| GET | `/api/v1/datasets/{dataset_id}/export` | Export one real snapshot to CSV. |
| GET | `/api/v1/audit` | Read persisted audit events. |

Command mutations use a durable idempotency key. The [generated OpenAPI reference](interfaces/openapi.json) and `http://127.0.0.1:8000/openapi.json` contain the route schemas. Snapshot IDs are strings to preserve the integer precision of Iceberg identifiers in JavaScript.

## Dataset run flow

1. Register an immutable contract version.
2. Upload CSV or flat JSON. The API returns the content hash and stores source bytes by dataset and content.
3. Admit a run. The API persists the run and queue job, then returns the run ID.
4. The background worker profiles, validates and deduplicates. Rows with contract violations wait for review.
5. An operator approves, rejects or edits a versioned proposal. An edit creates a new revision that requires review.
6. The worker independently verifies approved row dispositions and candidate contents before attempting publication.
7. The Iceberg publisher records an intent, writes and reloads the catalog, reconciles snapshots and scans the resulting version.
8. Run report, events, audit, snapshot history and exports expose persisted results.
