# Start VeriForge AI in Codex Desktop

This original kickoff guide retains historical project names in its instructions. For the current setup, use the [README](README.md).

## Existing workspace

For release work, start with the [current release evidence](docs/evidence/final-release.md), [requirement ledger](AUDIT_TRACEABILITY.md) and [local runbooks](docs/runbooks/). The kickoff instructions below are retained for initial setup.

1. Create a local folder named `lakeguard-ai`, extract all eight files into it and initialize a Git repository (or ask Codex to do so). Open the folder in Codex Desktop.
2. Paste the following prompt. Keep the architecture and AGENTS.md in the project so subsequent tasks can read them.

## Master kickoff prompt

You are the lead engineer and integration owner for LakeGuard AI. Read AGENTS.md, DEEP_TECHNICAL_ARCHITECTURE.md, IMPLEMENTATION_CONTRACTS.md and REVIEW_AND_RELEASE.md in full. Build the advanced local-first MVP using Codex, reusing audited open-source components where appropriate. Do not assume the target architecture is already implemented.

Begin Phase 0 now: inspect the local environment (OS, CPU/RAM/disk, Git, Python, Node, Docker and optional model availability). Evaluate https://github.com/Nithya656/etl-genie at a recorded commit in an isolated directory: inspect license, dependencies, tools, agent code, file handling and run its baseline with synthetic data if safe. Do not spend more than 45 minutes on the candidate. Compare selective reuse with assembling the documented frameworks. Record findings, actual commands and results in docs/evidence/phase-0.md, create ADRs, propose exact compatible versions and a task dependency graph. Ask me to approve the foundation and any paid model use before proceeding. Do not install global tools, expose services, publish repositories or delete existing files without approval.

After I approve, execute phases 1–6 from the architecture. Build and test a deterministic vertical slice first, then real Iceberg versioning, durable LangGraph approval, autonomous jobs and integrated UI. Use worktrees for independent modules only after shared contracts are committed. Keep one integration owner for schemas, migrations and merges. At every milestone update docs, run tests and report real evidence. If a feature is blocked, preserve a working baseline, explain the issue and propose a bounded fallback. Never replace actual backend functionality with simulated UI data.

## Parallel task prompts (after shared contracts exist)

- Data engine: own ingestion/quality and their tests. Implement FR-001–003 and FR-011; preserve raw hashes and disjoint row dispositions. Do not edit shared schemas without coordination.
- Lakehouse: own lakehouse module and integration tests. Implement FR-008/012 with real PyIceberg snapshots, publication intents and fault-injection reconciliation. No fake snapshot IDs.
- Agents/governance: own agents, orchestration, governance and executor. Implement FR-005–007/013; test stale approval, rejection, restart and unsafe proposals. Use stub only for CI and label real-provider smoke separately.
- Worker: own jobs/scheduling and their tests. Implement FR-004/009, leases, backpressure and restart behavior. Coordinate database migrations with integration owner.
- Frontend: own frontend only. Implement FR-010 using actual API contracts; include approval review, run timeline and snapshot history, loading/error/empty states and Playwright tests.
- QA/release: own end-to-end tests, evidence and runbooks. Independently verify counts, approval restart, commit crash recovery, security checks, backup/restore and README setup.

## Final acceptance prompt

Audit the implementation against every FR and NFR in the architecture. Run all available tests, build and start the real app. Execute the synthetic demonstration including two actual snapshots, approval across restart, rejection without publication, multiple datasets and SQL report/export. Record commands, exit codes, commit hash, environment, snapshot IDs and measured counts. Mark every requirement PASS, FAIL or NOT TESTED with evidence. Fix critical failures before release; disclose deferred features. Update the master architecture to distinguish actual and target behavior. Prepare README, attribution, demo instructions and genuine challenge evidence checklist. Do not submit or publish anything without my explicit approval.

V2 gate (retained): before feature development, run isolated spikes for actual PyIceberg overwrite snapshot sequence and LangGraph checkpoint restart. Record behavior and adjust ADRs. Follow the normative implementation contracts and release checklist. Produce the template's per-element records as implementation proceeds. Never mark untested requirements PASS.


V3 mandatory: read V3_ENGINEERING_SPEC.md, ELEMENT_RECORDS.md and AUDIT_TRACEABILITY.md before Phase 0. V3 engineering spec overrides conflicting earlier contracts. Use the audit ledger and complete individual element records as implementation proceeds. Do not claim complete documentation or advanced MVP without actual evidence.
