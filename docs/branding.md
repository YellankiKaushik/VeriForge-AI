# Naming and compatibility

VeriForge AI is the application identity. The primary Python package is `veriforge`, the distribution is `veriforge-ai`, and current environment settings use `VERIFORGE_`. Use `python -m veriforge.demo` for the isolated demonstration and `python -m veriforge.guided_demo` for the opt-in running workspace.

The migration preserves the following persisted contracts.

| Legacy reference | Reason and behavior |
|---|---|
| `backend/lakeguard` | Small compatibility package resolves historical LangGraph checkpoint type names to the current typed records. It contains no application entry points. |
| `LAKEGUARD_` settings | Non-secret settings remain readable with a deprecation warning when the new setting is absent. New settings take precedence. Legacy data-directory and bootstrap-secret overrides are rejected. |
| Iceberg catalog and namespace | New catalogs use `veriforge`. Existing catalogs keep their recorded identity and absolute file references. Unknown or mixed catalog identities block access for review. |
| Snapshot properties | New writes use `veriforge.*`. Recovery reads both generations and rejects conflicting values. |
| Graph, prompt and operation identifiers | Existing version strings and deterministic UUID domains remain stable so stored checkpoints and publication intents can be reconciled. |
| Reserved input fields | Both old and new system prefixes are reserved. New quarantine exports use the VeriForge prefix. |
| Historical evidence | Earlier reports, screenshots and Git history retain their original names and results. They describe the versions that produced them. |

The migration does not relocate or overwrite an existing warehouse. Use the [backup and restore runbook](runbooks/backup-restore.md) for state transfer and review absolute Iceberg references. The canonical development startup requires a workspace ownership marker and refuses foreign or unmarked state. Compatibility behavior is covered by `tests/test_veriforge_migration.py`.
