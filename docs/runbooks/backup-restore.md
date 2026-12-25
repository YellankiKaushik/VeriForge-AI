# Local backup and restoration

Stop the local development services and worker before taking a backup. Do not start another API, worker, or maintenance process until it finishes. The command checks the development service marker and API port and holds the worker lock. SQLite databases are copied with the SQLite online backup API. The manifest records hashes for all state files, including catalog files, warehouse data, raw inputs, checkpoints, and operational audit records. Runtime markers and lock files are excluded.

From the repository root in PowerShell, after stopping the services, choose a new directory outside the data root:

```powershell
.\backend\.venv\Scripts\python.exe -m veriforge.cli backup --data-dir .\var --output C:\VeriForgeBackups\backup-20261224
```

Store backups in a restricted location. They include application data. The bootstrap credential is excluded. The manifest contains configuration metadata and file hashes. Reconfigure environment variables and credentials separately when required.

Restoration refuses to overwrite an existing directory. Iceberg metadata contains absolute file references, so restore requires the original data-root path. Preserve the original directory separately before restoring. Keep services stopped and ensure the original path is absent, then run

```powershell
.\backend\.venv\Scripts\python.exe -m veriforge.cli restore --source C:\VeriForgeBackups\backup-20261224 --target C:\path\to\original\var
```

The command checks file hashes and SQLite integrity, restores into a staging directory, then scans every Iceberg snapshot at its original path. It reports snapshot row counts and numeric sums. If verification after the directory is installed fails, keep services stopped and investigate the restored directory and backup. The command does not remove it automatically. Restore to a different path requires a separately engineered Iceberg reference migration.

After a verified restore, run `python -m veriforge.cli init --data-dir <original-path>` to create a new bootstrap credential before starting the services.
