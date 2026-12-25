# Version 3 audit and release checklist

## Current release review

The VeriForge AI rebrand and local release verification are recorded in [rebrand evidence](docs/evidence/rebrand-release.md) and [security checks](docs/evidence/rebrand-security.md). Earlier release results below remain historical.

See [final release evidence](docs/evidence/final-release.md) for current verification, outstanding gates and local readiness. The historical review below records earlier milestone results.

Review date 2026-12-24; current release evidence is dated 2026-12-25. Compared the supplied template and v1 master, AGENTS and kickoff. All numbered sections 0–48 exist; v1 is a condensed design, not a complete implementation record. V2 preserves the master and adds normative implementation contracts. The template's 37-question per-element checklist remains incomplete for every individual API, table, event and resource. The current verified implementation, capacity and recovery evidence are in [final release evidence](docs/evidence/final-release.md). That evidence supersedes the earlier pre-implementation gate statements below. Security testing remains NOT_TESTED.

## Integrated workspace update

The foundation is approved. Current local evidence includes a deterministic Silver and physical Gold demo, backend acceptance tests, frontend lint/typecheck/build, standard and provider-outage browser flows, subprocess crash recovery, backup and restore, bounded capacity tests and a real local Ollama role workflow. Current commands and outcomes are recorded in `docs/evidence/final-release.md`. The application is a local MVP candidate, not production-ready. Security assessment, full per-element 37-question records, remote CI execution and sustained capacity remain open. FR-012 is PASS against its documented crash-recovery criteria.

| Template sections | V1 assessment | V2 action / remaining gate |
|---|---|---|
| 0–3 | baseline | retain ownership, scope and assumptions; maintainer signoff pending |
| 4–7 | baseline | contracts and test matrix; actual traceability pending |
| 8–9 | compressed | component ports, graph, concurrency, approval and commit algorithms |
| 10–11 | compressed | endpoint schemas, queue and decision contracts; generated OpenAPI pending |
| 12–14 | partial | parsing semantics, schema refinements, security tests; actual DDL pending |
| 15–20 | partial | startup, recovery, metrics and alert actions; measurements pending |
| 21–24 | partial | verification matrix, CI and worker algorithm; execution pending |
| 25–33 | baseline | dependency pinning, upgrade and restore gates; exact versions pending |
| 34 | partial | three role prompts, provider interface and evaluation |
| 35,37 | N/A | single operator, no native mobile |
| 36,38 | partial | UI acceptance and real Iceberg fixture |
| 39–48 | baseline | release evidence and challenge checklist; actual review pending |

## Challenge acceptance (OLake guide and form previously supplied)

- Use Codex desktop, local project, same account email; custom implementation and testing in Codex.
- Demonstrate actual prompt and executed result, not a mockup. Suggested CSV task: exact duplicate removal, missing flags, before/after counts. LakeGuard fixture covers it.
- Run actual tests and fix/retest failures. Save command output and commit; do not fabricate screenshots.
- Capture one readable screenshot with Codex prompt/result and visible date/time; hide secrets and private details; max 10 MB per form. Confirm current form instructions before submission.
- One submission before Dec 27 2026 23:59 IST per supplied campaign; verify organizer and eligibility, especially existing Plus subscription. No guaranteed reward.
- Optional GitHub link only after explicit publication approval. Provide truthful 1–2 sentence implementation/testing description based on observed results. Submit personally with correct requested details.

## Codex documentation completion gate

For every component, API, database, queue, event, scheduled job, pipeline, model and infrastructure resource create a record under docs/components or docs/interfaces answering the template's 37 questions: identity, purpose, owner, responsibilities/non-responsibilities, inputs/outputs, dependents/dependencies, owned data, interfaces, runtime, configuration, security/permissions/sensitive data, concurrency/idempotency, dependency failure/crash, timeout/retry, monitoring/health/alerts, performance target/tested capacity/scaling, tests, deployment/rollback/recovery, runbook, limitations/debt, ADRs and open questions. Link source paths and tests. Mark unknowns TBD with reason and owner; mark nonapplicable N/A with reason. Do not claim all records complete until reviewed.

Phase 0 gate: environment, pinned upstream commit/license, baseline result, dependency lock strategy, real Iceberg overwrite spike and checkpoint restart spike. Approve foundation. Phase 1 gate: fixture counts and report. Phase 2: actual snapshots and crash reconciliation. Phase 3: durable approvals and real model smoke or disclosed fallback. Phase 4: multiple datasets and autonomous triggers. Phase 5: actual integrated UI. Phase 6: all P0 tests, evidence, docs, submission screenshot. If deadline pressure, cut P1 first; disclose any P0 omissions. Reserve submission buffer. No public deployment or production readiness claim.


V3 mandatory: read V3_ENGINEERING_SPEC.md, ELEMENT_RECORDS.md and AUDIT_TRACEABILITY.md before Phase 0. V3 engineering spec overrides conflicting earlier contracts. Use the audit ledger and complete individual element records as implementation proceeds. Do not claim complete documentation or advanced MVP without actual evidence.
