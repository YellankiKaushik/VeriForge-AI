# Backup and restore verification

On 2026-12-24, `backend\.venv\Scripts\python.exe -m pytest -q -s tests/test_backup_restore.py` exited 0 with 2 passed and one PyIceberg unmatched-delete warning. The test used an isolated temporary data root with three SQLite databases, a pending approval and LangGraph checkpoint, audit records, raw input files, and a physical Silver table with historical snapshots.

The latest measured backup took 0.173 seconds for 18 files totaling 331,922 bytes. Restoration took 0.131 seconds. The bootstrap credential was excluded. SQLite integrity passed. The restored snapshots contained 2 rows totaling 30.00, an overwrite delete snapshot with 0 rows, and 3 rows totaling 60.00. The test also verified the restored pending approval, checkpoint, run history, audit record, current and historical data, and refusal to overwrite or relocate the data root. An active local API listener was rejected by the backup command.

These timings describe the synthetic fixture only. Backups require quiesced writers. Absolute Iceberg references require restoration at the recorded path. See [the runbook](../runbooks/backup-restore.md) for the recovery procedure.
