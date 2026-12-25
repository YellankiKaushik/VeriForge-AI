# LakeGuard AI — Codex working agreements

## Release evidence

Preserve the local state boundary in the [backup runbook](docs/runbooks/backup-restore.md). Current verification and limitations are recorded in [final release evidence](docs/evidence/final-release.md).

Read DEEP_TECHNICAL_ARCHITECTURE.md (or docs/DEEP_TECHNICAL_ARCHITECTURE.md if moved) and CODEX_START.md, IMPLEMENTATION_CONTRACTS.md and REVIEW_AND_RELEASE.md before changing code. Treat architecture as a draft target, not implemented fact.

- Start with Phase 0. Inspect the environment and evaluate ETL Genie at a pinned commit in isolation. Review licenses and dependencies before reuse; preserve notices. Timebox evaluation to 45 minutes.
- Work autonomously on reversible local coding, testing and debugging. Ask before paid inference, credentials, external publishing, destructive commands, security boundary changes or major scope changes.
- Never expose services publicly or use real customer data. Never commit secrets, raw data or local runtime files.
- Agents propose typed operations; deterministic policy and independent verification authorize execution. No arbitrary model-generated SQL, shell or filesystem writes.
- Implement a vertical slice before parallel work. Shared schemas and migrations have one integration owner. Use separate Git worktrees for disjoint tasks; review diffs before merging.
- Every change includes tests. Run relevant checks and report actual commands, exit codes, failures and remaining risks. Never fabricate tests, screenshots, metrics or model calls.
- Persist approvals, reconcile ambiguous Iceberg commits, preserve source bytes and verify row disposition invariants.
- Keep documentation, ADRs and evidence current. Do not call a feature complete until its acceptance tests pass.
- If blocked, attempt bounded diagnosis, record the blocker and continue independent safe work. Do not bypass approval gates to finish faster.


V3 mandatory: read V3_ENGINEERING_SPEC.md, ELEMENT_RECORDS.md and AUDIT_TRACEABILITY.md before Phase 0. V3 engineering spec overrides conflicting earlier contracts. Use the audit ledger and complete individual element records as implementation proceeds. Do not claim complete documentation or advanced MVP without actual evidence.
