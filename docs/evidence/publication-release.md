# Publication recovery and Gold evidence

The subprocess tests in `tests/test_worker_crash_recovery.py` terminate a worker after the real Iceberg commit and before the SQLite ledger update, after intent creation, after write admission, after the Silver ledger commit, and after the Gold catalog commit. Separate restart processes reconcile the operation. Repeated restarts preserve the same logical publication. A write admitted without a matching snapshot remains in `RECOVERY_REQUIRED`.

`tests/test_gold_publication.py` runs the synthetic sales workflow against physical Silver and Gold tables. Historical Gold versions contain 7 orders totaling 280.00 and 8 orders totaling 370.00. Each row identifies its source Silver snapshot and candidate hash. Replaying the first Gold operation does not add snapshots.

The Gold transform is configured for the sales contract shape. Other dataset contracts publish Silver only. Silver and Gold have separate commits and ledgers. A Gold failure leaves the run in recovery until reconciliation succeeds. See [ADR 011](../adr/ADR-011-physical-gold.md).
