# VeriForge AI local architecture

The workspace uses the `veriforge` Python package and `VERIFORGE_` settings. New catalogs and snapshot properties use the current identity. Historical checkpoints, catalog identities and operation IDs remain readable through the [compatibility boundary](branding.md). The UI reads actual API state and keeps operator decisions separate from model proposals.

```mermaid
flowchart LR
  UI[Next.js control center] --> API[FastAPI]
  API --> DB[(Operational SQLite)]
  API --> Raw[Immutable raw files]
  Worker[Worker and scheduler] --> DB
  Worker --> Raw
  Worker --> Graph[LangGraph roles and approval graph]
  Graph --> CP[(SQLite checkpoints)]
  Graph --> Provider[Rules or local model]
  Worker --> Verify[Deterministic verification]
  Verify --> Silver[Silver Iceberg]
  Silver --> Gold[Sales Gold Iceberg]
  Silver --> Catalog[(SQLite catalog and warehouse)]
  Gold --> Catalog
  API --> Catalog
```

## Approval lifecycle

```mermaid
stateDiagram-v2
  [*] --> Waiting: proposal persisted
  Waiting --> Rejected: reject or expire
  Waiting --> Waiting: edit creates revision
  Waiting --> Queued: approve and persist resume intent
  Queued --> Verifying: worker resumes checkpoint
  Verifying --> Publishing: independent checks pass
  Publishing --> Succeeded: required publications reconciled
  Publishing --> RecoveryRequired: outcome cannot be verified
```

## Publication sequence

```mermaid
sequenceDiagram
  participant W as Worker
  participant D as SQLite ledger
  participant I as Iceberg catalog
  W->>D: Persist intent and expected base
  W->>D: Record write admission
  W->>I: Overwrite with operation properties
  W->>I: Read snapshots and verify logical hash
  W->>D: Commit snapshot sequence
  W->>I: Read verified Silver and publish Gold if applicable
  W->>D: Record successful run
```

The worker owns the local process lock. SQLite records the intent before the catalog write. Iceberg may create a delete and an append snapshot for one overwrite. Reconciliation verifies the contiguous sequence and final content. An admitted write without a verified sequence is held for recovery. The separate Gold transaction follows the same protocol. See [backup and restore](runbooks/backup-restore.md) for the consistent local state boundary.
