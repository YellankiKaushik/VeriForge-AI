# Final handover element records

This record covers the checkpoint serializer and its integration with the existing security and recovery boundaries. The [release records](rebrand-elements.md), [interface inventory](as-built-inventory.md) and [earlier records](release-elements.md) cover the surrounding application. Evidence is in the [final handover](../evidence/final-handover.md).

| Question | As built |
|---|---|
| 01 Identity | `backend/veriforge/orchestration/checkpoint.py`, `checkpoint_serializer` |
| 02 Purpose | Persist and restore typed workflow state |
| 03 Owner | Orchestration maintainer |
| 04 Responsibility | Configure serialization for both SQLite savers |
| 05 Boundary | Checkpoints retain workflow state. Operational records govern decisions and publication. |
| 06 Inputs | Typed graph state and serialized checkpoint bytes |
| 07 Outputs | Restored application records and graph state |
| 08 Dependents | Approval resume, agent workflow and worker recovery |
| 09 Dependencies | LangGraph checkpoint SQLite, Pydantic, SQLite |
| 10 Owned data | Checkpoint database, separate from operational SQLite |
| 11 Interface | `SqliteGraphCheckpoint`, `AsyncSqliteGraphCheckpoint` |
| 12 Runtime | Synchronous or asynchronous SQLite saver |
| 13 Configuration | Checkpoint path from application settings |
| 14 Controls | Explicit application type allowlist and no pickle fallback |
| 15 Permissions | Local process access to the checkpoint file |
| 16 Data handling | Typed aggregate context and bounded agent outputs |
| 17 Concurrency | WAL and five-second busy timeout |
| 18 Idempotency | Graph continuation uses persisted thread state. Publication remains separately reconciled. |
| 19 Dependency failure | Invalid or unavailable checkpoint state fails the workflow |
| 20 Crash | Reopen the same checkpoint store and resume through the worker |
| 21 Timeout | SQLite busy timeout is 5000 ms |
| 22 Retry | Worker recovery follows persisted operational state |
| 23 Monitoring | Run and audit events record workflow outcomes |
| 24 Health evidence | Checkpoint, approval and restart tests in the full suite |
| 25 Alerts | No external alert service |
| 26 Performance target | No independent sustained target established |
| 27 Tested capacity | Local bounded concurrency tests only |
| 28 Scaling | Single-host SQLite boundary |
| 29 Tests | `tests/test_agent_runtime.py`, `tests/test_worker_crash_recovery.py`, `tests/test_backup_restore.py` |
| 30 Deployment | Local Windows application processes |
| 31 Rollback | Preserve a consistent backup before changing checkpoint versions |
| 32 Recovery | Follow the [backup runbook](../runbooks/backup-restore.md) |
| 33 Runbook | [Manual handover](../runbooks/manual-handover.md) |
| 34 Limitations | Allowlisted record changes require compatibility tests |
| 35 Technical debt | Review serializer compatibility on dependency upgrades |
| 36 Decisions | [SQLite ownership](../adr/ADR-002-sqlite-state-ownership.md), [checkpoint ADR](../adr/ADR-003-langgraph-sqlite-checkpoint.md) |
| 37 Open questions | Long-running operational behavior remains unmeasured |
