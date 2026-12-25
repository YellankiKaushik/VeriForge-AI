# V3 audit and traceability

The [final handover report](docs/evidence/final-handover.md) records the 91-test backend run, browser and accessibility checks, dependency audits, Bandit review and fresh deterministic demonstration. Security and checkpoint changes are covered by `tests/test_agent_runtime.py` and `tests/test_worker_crash_recovery.py`. The [handover element record](docs/components/handover-elements.md) describes the checkpoint allowlist. The existing requirement statuses below retain their documented scope. Remote CI, sustained capacity and unsupported Gold aggregation shapes remain unverified.

## Release evidence

The [final handover](docs/evidence/final-handover.md) records the latest security, accessibility and checkout checks. The [earlier release review](docs/evidence/rebrand-release.md) and [security review](docs/evidence/rebrand-security.md) preserve previous results. The [interface inventory](docs/components/as-built-inventory.md) and [release element records](docs/components/rebrand-elements.md) extend the as-built documentation. Historical results below retain their original context.

The current requirement rows below link to [publication](docs/evidence/publication-release.md), [backup](docs/evidence/backup-restore.md), [capacity](docs/evidence/capacity-concurrency.md), [accessibility](docs/evidence/accessibility.md), [runtime](docs/evidence/runtime-release.md), and [security assessment status](docs/evidence/security-assessment.md). [Final release evidence](docs/evidence/final-release.md) records the latest actual local check results and excluded security tests.
Compared the original template, V2 files and OLake guide. All 49 numbered main sections exist. This is a heading-level inventory, not proof every subsection is fully answered. Ten component records preserve the 37-question design sequence and now link to implementation evidence. Per-API, table, event, model, job and infrastructure records still need a field-by-field as-built review. Current verified outcomes and gaps are recorded below.
## Template subsection inventory
| Original subsection | Design location | Status |
|---|---|---|
| 0.1 Document Identity `[REQUIRED]` | Master §0 | Design coverage to verify; evidence pending |
| 0.2 Document Purpose `[REQUIRED]` | Master §0 | Design coverage to verify; evidence pending |
| 0.3 Intended Audience `[REQUIRED]` | Master §0 | Design coverage to verify; evidence pending |
| 0.4 Ownership `[OWNER]` | Master §0 | Design coverage to verify; evidence pending |
| 0.5 Review and Approval | Master §0 | Design coverage to verify; evidence pending |
| 0.6 Revision History | Master §0 | Design coverage to verify; evidence pending |
| 1.1 System Summary `[REQUIRED]` | Master §1 | Design coverage to verify; evidence pending |
| 1.2 One-Minute Architecture | Master §1 | Design coverage to verify; evidence pending |
| 1.3 Architecture at a Glance | Master §1 | Design coverage to verify; evidence pending |
| 2.1 Problem Statement `[REQUIRED]` | Master §2 | Design coverage to verify; evidence pending |
| 2.2 Business Goals | Master §2 | Design coverage to verify; evidence pending |
| 2.3 Technical Goals | Master §2 | Design coverage to verify; evidence pending |
| 2.4 Non-Goals `[REQUIRED]` | Master §2 | Design coverage to verify; evidence pending |
| 2.5 In Scope | Master §2 | Design coverage to verify; evidence pending |
| 2.6 Out of Scope | Master §2 | Design coverage to verify; evidence pending |
| 2.7 Assumptions | Master §2 | Design coverage to verify; evidence pending |
| 2.8 Constraints | Master §2 | Design coverage to verify; evidence pending |
| 3.1 Stakeholder Register | Master §3 | Design coverage to verify; evidence pending |
| 3.2 Architecture Drivers `[REQUIRED]` | Master §3 | Design coverage to verify; evidence pending |
| 3.3 Architecture Principles | Master §3 | Design coverage to verify; evidence pending |
| 4.1 Functional Requirements | Master §4 | Design coverage to verify; evidence pending |
| 4.2 Non-Functional Requirements | Master §4 | Design coverage to verify; evidence pending |
| 4.3 Quality Attribute Scenarios | Master §4 | Design coverage to verify; evidence pending |
| 4.4 Requirements Traceability | Master §4 | Design coverage to verify; evidence pending |
| 5.1 System of Interest `[REQUIRED]` | Master §5 | Design coverage to verify; evidence pending |
| 5.2 Actors | Master §5 | Design coverage to verify; evidence pending |
| 5.3 External Systems | Master §5 | Design coverage to verify; evidence pending |
| 5.4 System Context Diagram `[REQUIRED]` | Master §5 | Design coverage to verify; evidence pending |
| 5.5 Trust Boundaries | Master §5 | Design coverage to verify; evidence pending |
| 6.1 Architectural Approach `[REQUIRED]` | Master §6 | Design coverage to verify; evidence pending |
| 6.2 Major Architecture Decisions | Master §6 | Design coverage to verify; evidence pending |
| 6.3 Technology Stack | Master §6 | Design coverage to verify; evidence pending |
| 7.1 Logical Architecture | Master §7 | Design coverage to verify; evidence pending |
| 7.2 Container Architecture `[REQUIRED]` | Master §7 | Design coverage to verify; evidence pending |
| 7.3 C4 Container Diagram | Master §7 | Design coverage to verify; evidence pending |
| 7.4 Dependency Map | Master §7 | Design coverage to verify; evidence pending |
| 7.5 Dependency Criticality | Master §7 | Design coverage to verify; evidence pending |
| 9.1 Runtime Model | Master §9; V3 spec / element records | Design coverage to verify; evidence pending |
| 9.2 Primary Request Flow | Master §9; V3 spec / element records | Design coverage to verify; evidence pending |
| 9.3 Critical Workflow Documentation | Master §9; V3 spec / element records | Design coverage to verify; evidence pending |
| 9.4 Concurrency Model | Master §9; V3 spec / element records | Design coverage to verify; evidence pending |
| 9.5 Transaction Boundaries | Master §9; V3 spec / element records | Design coverage to verify; evidence pending |
| 9.6 Idempotency | Master §9; V3 spec / element records | Design coverage to verify; evidence pending |
| 10.1 Interface Catalogue | Master §10; V3 spec / element records | Design coverage to verify; evidence pending |
| 10.2 HTTP API Standards | Master §10; V3 spec / element records | Design coverage to verify; evidence pending |
| 10.3 Endpoint Specification | Master §10; V3 spec / element records | Design coverage to verify; evidence pending |
| 10.4 Standard Error Model | Master §10; V3 spec / element records | Design coverage to verify; evidence pending |
| 10.5 API Compatibility | Master §10; V3 spec / element records | Design coverage to verify; evidence pending |
| 10.6 Contract Testing | Master §10; V3 spec / element records | Design coverage to verify; evidence pending |
| 11.1 Messaging Overview | Master §11 | Design coverage to verify; evidence pending |
| 11.2 Topic/Queue Catalogue | Master §11 | Design coverage to verify; evidence pending |
| 11.3 Event Contract | Master §11 | Design coverage to verify; evidence pending |
| 11.4 Delivery Semantics | Master §11 | Design coverage to verify; evidence pending |
| 11.5 Retry Strategy | Master §11 | Design coverage to verify; evidence pending |
| 11.6 Dead-Letter Handling | Master §11 | Design coverage to verify; evidence pending |
| 11.7 Schema Evolution | Master §11 | Design coverage to verify; evidence pending |
| 12.1 Data Architecture Overview | Master §12; V3 spec / element records | Design coverage to verify; evidence pending |
| 12.2 Data Ownership | Master §12; V3 spec / element records | Design coverage to verify; evidence pending |
| 12.3 Conceptual Data Model | Master §12; V3 spec / element records | Design coverage to verify; evidence pending |
| 12.4 Entity Relationship Diagram | Master §12; V3 spec / element records | Design coverage to verify; evidence pending |
| 12.5 Physical Database Schema | Master §12; V3 spec / element records | Design coverage to verify; evidence pending |
| 12.6 Data Dictionary | Master §12; V3 spec / element records | Design coverage to verify; evidence pending |
| 12.7 Transaction Model | Master §12; V3 spec / element records | Design coverage to verify; evidence pending |
| 12.8 Consistency Model | Master §12; V3 spec / element records | Design coverage to verify; evidence pending |
| 12.9 Index Strategy | Master §12; V3 spec / element records | Design coverage to verify; evidence pending |
| 12.10 Data Lifecycle | Master §12; V3 spec / element records | Design coverage to verify; evidence pending |
| 12.11 Retention Policy | Master §12; V3 spec / element records | Design coverage to verify; evidence pending |
| 12.12 Schema Migration Strategy | Master §12; V3 spec / element records | Design coverage to verify; evidence pending |
| 12.13 Data Quality | Master §12; V3 spec / element records | Design coverage to verify; evidence pending |
| 12.14 Data Lineage | Master §12; V3 spec / element records | Design coverage to verify; evidence pending |
| 13.1 Security Objectives `[REQUIRED]` | Master §13 | Design coverage to verify; evidence pending |
| 13.2 Asset Inventory | Master §13 | Design coverage to verify; evidence pending |
| 13.3 Attack Surface | Master §13 | Design coverage to verify; evidence pending |
| 13.4 Threat Model | Master §13 | Design coverage to verify; evidence pending |
| 13.5 Authentication | Master §13 | Design coverage to verify; evidence pending |
| 13.6 Authorization | Master §13 | Design coverage to verify; evidence pending |
| 13.7 Session Management | Master §13 | Design coverage to verify; evidence pending |
| 13.8 Secrets Management | Master §13 | Design coverage to verify; evidence pending |
| 13.9 Encryption | Master §13 | Design coverage to verify; evidence pending |
| 13.10 Input Security | Master §13 | Design coverage to verify; evidence pending |
| 13.11 Audit Logging | Master §13 | Design coverage to verify; evidence pending |
| 13.12 Security Logging and Monitoring | Master §13 | Design coverage to verify; evidence pending |
| 13.13 Software Supply Chain Security | Master §13 | Design coverage to verify; evidence pending |
| 13.14 Vulnerability Management | Master §13 | Design coverage to verify; evidence pending |
| 13.15 Security Testing | Master §13 | Design coverage to verify; evidence pending |
| 13.16 Security Exceptions | Master §13 | Design coverage to verify; evidence pending |
| 14.1 Personal Data Inventory | Master §14 | Design coverage to verify; evidence pending |
| 14.2 Data Minimization | Master §14 | Design coverage to verify; evidence pending |
| 14.3 Data Subject Operations | Master §14 | Design coverage to verify; evidence pending |
| 14.4 Data Residency | Master §14 | Design coverage to verify; evidence pending |
| 14.5 Sensitive Data Logging | Master §14 | Design coverage to verify; evidence pending |
| 15.1 Environment Matrix | Master §15 | Design coverage to verify; evidence pending |
| 15.2 Cloud/Platform Architecture | Master §15 | Design coverage to verify; evidence pending |
| 15.3 Deployment Diagram | Master §15 | Design coverage to verify; evidence pending |
| 15.4 Network Architecture | Master §15 | Design coverage to verify; evidence pending |
| 15.5 Port and Protocol Matrix | Master §15 | Design coverage to verify; evidence pending |
| 15.6 Compute Architecture | Master §15 | Design coverage to verify; evidence pending |
| 15.7 Container Architecture `[CONDITIONAL]` | Master §15 | Design coverage to verify; evidence pending |
| 15.8 Kubernetes Architecture `[CONDITIONAL]` | Master §15 | Design coverage to verify; evidence pending |
| 15.9 Infrastructure as Code | Master §15 | Design coverage to verify; evidence pending |
| 15.10 DNS and Certificates | Master §15 | Design coverage to verify; evidence pending |
| 15.11 Environment Configuration | Master §15 | Design coverage to verify; evidence pending |
| 16.1 Workload Model | Master §16 | Design coverage to verify; evidence pending |
| 16.2 Performance Targets | Master §16 | Design coverage to verify; evidence pending |
| 16.3 Scaling Strategy | Master §16 | Design coverage to verify; evidence pending |
| 16.4 Bottlenecks | Master §16 | Design coverage to verify; evidence pending |
| 16.5 Connection Pools | Master §16 | Design coverage to verify; evidence pending |
| 16.6 Cache Strategy `[CONDITIONAL]` | Master §16 | Design coverage to verify; evidence pending |
| 16.7 Performance Test Results `[EVIDENCE]` | Master §16 | Design coverage to verify; evidence pending |
| 17.1 Reliability Objectives | Master §17; V3 spec / element records | Design coverage to verify; evidence pending |
| 17.2 Failure Mode Catalogue | Master §17; V3 spec / element records | Design coverage to verify; evidence pending |
| 17.3 Timeout Strategy | Master §17; V3 spec / element records | Design coverage to verify; evidence pending |
| 17.4 Retry Strategy | Master §17; V3 spec / element records | Design coverage to verify; evidence pending |
| 17.5 Circuit Breakers | Master §17; V3 spec / element records | Design coverage to verify; evidence pending |
| 17.6 Bulkheads | Master §17; V3 spec / element records | Design coverage to verify; evidence pending |
| 17.7 Backpressure | Master §17; V3 spec / element records | Design coverage to verify; evidence pending |
| 17.8 Load Shedding | Master §17; V3 spec / element records | Design coverage to verify; evidence pending |
| 17.9 Graceful Degradation | Master §17; V3 spec / element records | Design coverage to verify; evidence pending |
| 17.10 High Availability | Master §17; V3 spec / element records | Design coverage to verify; evidence pending |
| 17.11 Network Partition Behavior | Master §17; V3 spec / element records | Design coverage to verify; evidence pending |
| 18.1 Backup Strategy | Master §18; V3 spec / element records | Design coverage to verify; evidence pending |
| 18.2 Restore Procedure | Master §18; V3 spec / element records | Design coverage to verify; evidence pending |
| 18.3 Disaster Scenarios | Master §18; V3 spec / element records | Design coverage to verify; evidence pending |
| 18.4 Recovery Objectives | Master §18; V3 spec / element records | Design coverage to verify; evidence pending |
| 18.5 Disaster Recovery Test `[EVIDENCE]` | Master §18; V3 spec / element records | Design coverage to verify; evidence pending |
| 19.1 Observability Strategy | Master §19 | Design coverage to verify; evidence pending |
| 19.2 Logging Standard | Master §19 | Design coverage to verify; evidence pending |
| 19.3 Log-Level Policy | Master §19 | Design coverage to verify; evidence pending |
| 19.4 Metrics Catalogue | Master §19 | Design coverage to verify; evidence pending |
| 19.5 Distributed Tracing | Master §19 | Design coverage to verify; evidence pending |
| 19.6 Health Checks | Master §19 | Design coverage to verify; evidence pending |
| 19.7 Dashboards | Master §19 | Design coverage to verify; evidence pending |
| 19.8 Alert Catalogue | Master §19 | Design coverage to verify; evidence pending |
| 20.1 Service-Level Indicators | Master §20 | Design coverage to verify; evidence pending |
| 20.2 Service-Level Objectives | Master §20 | Design coverage to verify; evidence pending |
| 20.3 Error Budget | Master §20 | Design coverage to verify; evidence pending |
| 20.4 SLA `[CONDITIONAL]` | Master §20 | Design coverage to verify; evidence pending |
| 21.1 Test Strategy | Master §21 | Design coverage to verify; evidence pending |
| 21.2 Unit Testing | Master §21 | Design coverage to verify; evidence pending |
| 21.3 Integration Testing | Master §21 | Design coverage to verify; evidence pending |
| 21.4 API Contract Testing | Master §21 | Design coverage to verify; evidence pending |
| 21.5 End-to-End Testing | Master §21 | Design coverage to verify; evidence pending |
| 21.6 Performance Testing | Master §21 | Design coverage to verify; evidence pending |
| 21.7 Security Testing | Master §21 | Design coverage to verify; evidence pending |
| 21.8 Resilience Testing | Master §21 | Design coverage to verify; evidence pending |
| 21.9 Data Migration Testing | Master §21 | Design coverage to verify; evidence pending |
| 21.10 Test Data Management | Master §21 | Design coverage to verify; evidence pending |
| 21.11 Quality Gate | Master §21 | Design coverage to verify; evidence pending |
| 22.1 Source-Control Strategy | Master §22 | Design coverage to verify; evidence pending |
| 22.2 CI Pipeline | Master §22 | Design coverage to verify; evidence pending |
| 22.3 CD Pipeline | Master §22 | Design coverage to verify; evidence pending |
| 22.4 Pipeline Stage Specification | Master §22 | Design coverage to verify; evidence pending |
| 22.5 Artifact Management | Master §22 | Design coverage to verify; evidence pending |
| 22.6 Deployment Strategy | Master §22 | Design coverage to verify; evidence pending |
| 22.7 Production Verification | Master §22 | Design coverage to verify; evidence pending |
| 22.8 Rollback Strategy | Master §22 | Design coverage to verify; evidence pending |
| 22.9 Release Versioning | Master §22 | Design coverage to verify; evidence pending |
| 23.1 Operational Ownership | Master §23; V3 spec / element records | Design coverage to verify; evidence pending |
| 23.2 On-Call Model | Master §23; V3 spec / element records | Design coverage to verify; evidence pending |
| 23.3 Incident Severity | Master §23; V3 spec / element records | Design coverage to verify; evidence pending |
| 23.4 Incident Response | Master §23; V3 spec / element records | Design coverage to verify; evidence pending |
| 23.5 Runbook Template | Master §23; V3 spec / element records | Design coverage to verify; evidence pending |
| 23.6 Post-Incident Review | Master §23; V3 spec / element records | Design coverage to verify; evidence pending |
| 24.1 Job Catalogue | Master §24; V3 spec / element records | Design coverage to verify; evidence pending |
| 25.1 Dependency Inventory | Master §25 | Design coverage to verify; evidence pending |
| 25.2 Dependency Contract | Master §25 | Design coverage to verify; evidence pending |
| 25.3 Vendor Failure Strategy | Master §25 | Design coverage to verify; evidence pending |
| 26.1 Configuration Catalogue | Master §26 | Design coverage to verify; evidence pending |
| 26.2 Configuration Precedence | Master §26 | Design coverage to verify; evidence pending |
| 26.3 Dynamic Configuration | Master §26 | Design coverage to verify; evidence pending |
| 26.4 Feature Flags `[CONDITIONAL]` | Master §26 | Design coverage to verify; evidence pending |
| 27.1 Prerequisites | Master §27 | Design coverage to verify; evidence pending |
| 27.2 Repository Setup | Master §27 | Design coverage to verify; evidence pending |
| 27.3 Environment Configuration | Master §27 | Design coverage to verify; evidence pending |
| 27.4 Dependency Startup | Master §27 | Design coverage to verify; evidence pending |
| 27.5 Database Initialization | Master §27 | Design coverage to verify; evidence pending |
| 27.6 Build | Master §27 | Design coverage to verify; evidence pending |
| 27.7 Start Application | Master §27 | Design coverage to verify; evidence pending |
| 27.8 Verify Environment | Master §27 | Design coverage to verify; evidence pending |
| 27.9 Run Tests | Master §27 | Design coverage to verify; evidence pending |
| 27.10 Common Setup Problems | Master §27 | Design coverage to verify; evidence pending |
| 28.1 Repository Structure | Master §28 | Design coverage to verify; evidence pending |
| 28.2 Dependency Rules | Master §28 | Design coverage to verify; evidence pending |
| 28.3 Coding Standards | Master §28 | Design coverage to verify; evidence pending |
| 28.4 Development Workflow | Master §28 | Design coverage to verify; evidence pending |
| 30.1 Risk Register | Master §30 | Design coverage to verify; evidence pending |
| 30.2 Technical Debt Register | Master §30 | Design coverage to verify; evidence pending |
| 30.3 Known Limitations | Master §30 | Design coverage to verify; evidence pending |
| 30.4 Architecture Exceptions | Master §30 | Design coverage to verify; evidence pending |
| 31.1 Capacity Model | Master §31 | Design coverage to verify; evidence pending |
| 31.2 Capacity Forecast | Master §31 | Design coverage to verify; evidence pending |
| 31.3 Cost Drivers | Master §31 | Design coverage to verify; evidence pending |
| 31.4 Unit Economics `[CONDITIONAL]` | Master §31 | Design coverage to verify; evidence pending |
| 32.1 Current State | Master §32 | Design coverage to verify; evidence pending |
| 32.2 Target State | Master §32 | Design coverage to verify; evidence pending |
| 32.3 Migration Phases | Master §32 | Design coverage to verify; evidence pending |
| 32.4 Data Migration | Master §32 | Design coverage to verify; evidence pending |
| 32.5 Cutover Plan | Master §32 | Design coverage to verify; evidence pending |
| 34.1 AI Capability | Master §34; V3 spec / element records | Design coverage to verify; evidence pending |
| 34.2 Model Architecture | Master §34; V3 spec / element records | Design coverage to verify; evidence pending |
| 34.3 Prompt Architecture | Master §34; V3 spec / element records | Design coverage to verify; evidence pending |
| 34.4 Retrieval Architecture | Master §34; V3 spec / element records | Design coverage to verify; evidence pending |
| 34.5 AI Evaluation | Master §34; V3 spec / element records | Design coverage to verify; evidence pending |
| 34.6 Model Failure Handling | Master §34; V3 spec / element records | Design coverage to verify; evidence pending |
| 34.7 Model Observability | Master §34; V3 spec / element records | Design coverage to verify; evidence pending |
| 35.1 Tenant Model | Master §35 | N/A for local MVP; confirm |
| 35.2 Tenant Isolation | Master §35 | N/A for local MVP; confirm |
| 35.3 Tenant Provisioning | Master §35 | N/A for local MVP; confirm |
| 35.4 Tenant Deletion | Master §35 | N/A for local MVP; confirm |
| 35.5 Noisy-Neighbor Protection | Master §35 | N/A for local MVP; confirm |
| 36.1 Frontend Architecture | Master §36; V3 spec / element records | Design coverage to verify; evidence pending |
| 36.2 Component Hierarchy | Master §36; V3 spec / element records | Design coverage to verify; evidence pending |
| 36.3 Client-Side State | Master §36; V3 spec / element records | Design coverage to verify; evidence pending |
| 36.4 Browser Storage | Master §36; V3 spec / element records | Design coverage to verify; evidence pending |
| 36.5 Frontend Security | Master §36; V3 spec / element records | Design coverage to verify; evidence pending |
| 40.1 Troubleshooting Matrix | Master §40 | Design coverage to verify; evidence pending |
| 40.2 Error Catalogue | Master §40 | Design coverage to verify; evidence pending |
| 40.3 Diagnostic Entry Points | Master §40 | Design coverage to verify; evidence pending |

## Requirement evidence ledger
| Requirement | Test | Status | Required artifact |
|---|---|---|---|
| FR-001 | T01 | PASS | `docs/evidence/challenge-demo.md`, `docs/evidence/integration.md`; `tests/test_quality_pipeline.py`; actual CSV/JSON, HTTP upload, byte hash, limits and raw storage |
| FR-002 | T02 | PASS | `docs/evidence/integration.md`; `tests/test_quality_pipeline.py`; actual V3 v1/v2 profile and candidate evidence |
| FR-003 | T03 | PASS | `docs/evidence/integration.md`; `tests/test_quality_pipeline.py`, `tests/test_governance_api.py`; exact dedupe, disposition reconciliation and approved quarantine |
| FR-004 | T04 | PASS | `docs/evidence/integration.md`; `tests/test_scheduling_intake.py`, `frontend/e2e/veriforge.spec.ts`; dataset-scoped storage, persistent runs and jobs |
| FR-005 | T05 | PASS | `docs/evidence/integration.md`, `docs/evidence/agent-runtime.md`; actual Ollama investigator, remediator and reporter success on synthetic v1 |
| FR-006 | T06 | PASS | `docs/evidence/integration.md`; `tests/test_governance_api.py`, `tests/test_agent_runtime.py`; approve/reject/edit/expiry and approved run resume in a new worker process through Iceberg publication |
| FR-007 | T07 | PASS | `docs/evidence/integration.md`; `backend/veriforge/quality/verification.py`, `tests/test_quality_pipeline.py`; DuckDB totals, source ordinals and deliberately corrupted candidate rejection |
| FR-008 | T08 | PASS | `docs/evidence/integration.md`, `docs/evidence/phase-2-iceberg.md`; real Iceberg snapshots, historical scans, comparison and export |
| FR-009 | T09 | PASS | `docs/evidence/integration.md`; `tests/test_scheduling_intake.py`; background scheduled processing, folder intake, stabilization and duplicate prevention |
| FR-010 | T10 | PASS | `docs/evidence/integration.md`; `frontend/e2e/veriforge.spec.ts`, `frontend/e2e/provider-outage.spec.ts`; browser verified actual API data, approval, quality, agents, lakehouse, and provider-fallback reporting |
| FR-011 | T11 | PASS | `docs/evidence/integration.md`; actual DuckDB numeric aggregates in verified run report and real Iceberg CSV export |
| FR-012 | T12 | PASS | `docs/evidence/publication-release.md`; `tests/test_iceberg_publication.py`, `tests/test_worker_crash_recovery.py`; separate processes cover death before commit, after catalog commit before ledger update, and after ledger update before run completion. Replays verify one logical operation and preserve history. |
| FR-013 | T13 | PASS | `docs/evidence/integration.md`, `docs/evidence/agent-runtime.md`; deterministic rules mode, actual local model provider, and unavailable-provider fallback reporting have execution evidence |
| FR-014 | T14 | DEFERRED | P1 OLake connector remains outside approved V3 MVP scope. |
| NFR-PERF-001 | T17 | PARTIAL | `docs/evidence/capacity-concurrency.md` records bounded synthetic timings and input boundaries. Sustained throughput and latency targets remain unmeasured. |
| NFR-SEC-001 | T07,T13,T15 | PARTIAL | `docs/evidence/final-handover.md`; fixes and tests cover the four earlier Bandit findings. Independent adversarial review and production deployment assessment remain outside the local checks. |
| NFR-REC-001 | T06,T12,T16,T19 | PARTIAL | `docs/evidence/publication-release.md` and `docs/evidence/backup-restore.md` cover process crashes and timed restoration. Absolute Iceberg paths restrict restore to the recorded root. |
| NFR-SCALE-001 | T04,T17,T19 | PARTIAL | `docs/evidence/capacity-concurrency.md` covers eight admission threads, 100 queued datasets, limits and duplicate requests. Sustained load remains untested. |
| NFR-MNT-001 | T18 + CI | PARTIAL | Local lint, formatting, typecheck, build and browser tests passed. `.github/workflows/local-ci.yml` is configured. Remote execution remains unverified. npm peer-range warnings remain documented in integration evidence. |
| NFR-OBS-001 | T10,T19 | PARTIAL | Durable events, audit entries, reports and worker heartbeat are implemented and tested. Broader operational monitoring remains outstanding. |

## Phase 0 evidence ledger

Phase 0 spikes validate upstream/library behavior and local environment only; they do **not** pass application FR/NFR acceptance tests. Full commands, exit codes, versions, output facts, and limitations are in `docs/evidence/phase-0.md`. That report's approval-pending status is historical and was superseded by user approval.

| Phase 0 item | Status | Evidence |
|---|---|---|
| P0-ENV environment and hardware inventory | PARTIAL | Windows, CPU logical count, RAM, disk, NVIDIA GPU and installed tools recorded; WMI/CIM model inventory denied; Docker daemon down |
| P0-ETL pinned source, license, static review | PASS | Commit `9759aadb92eda4471264f75687b91ca77d1ad508`; MIT file and source review recorded |
| P0-ETL baseline | PASS_WITH_LIMITATION | Synthetic baseline completed after UTF-8 console override; default CP1252 console exits 1; program-reported duration is not a benchmark |
| P0-DEPS Python compatibility | PASS | Isolated Python 3.11.9 candidate imports and `pip check` exit 0; exact resolved versions recorded |
| P0-WEB frontend compatibility metadata | PARTIAL | Next.js/React/Node peer metadata checked; no frontend install or build |
| P0-ICEBERG history/properties/reconciliation | PASS | Real PyIceberg 0.12.0 table; overwrite operation created a contiguous delete/append sequence with properties and verified scan |
| P0-ICEBERG empty candidate behavior | PASS | Empty overwrite creates a delete/append sequence and leaves 0 current rows; product policy must reject empty candidates |
| P0-LANGGRAPH checkpoint/interrupt/restart | PASS | SQLite checkpoint persisted and resumed in a separate Python process; product handoff tests remain NOT_TESTED |
| P0-SQLITE concurrency and pragmas | PASS | WAL, FULL, foreign keys per connection, writer contention and retry verified on SQLite 3.45.1 |
| P0-OSLOCK worker lock semantics | PASS | Windows exclusive lock denied a second process while held and allowed acquisition after release |
| P0-LLM provider/structured output | PARTIAL | Ollama adapter structured runnable constructed and local schema guard tested; local provider unreachable; zero model calls |
| P0-FOUNDATION ADR/plan/skeleton | PASS | `docs/adr/`, `docs/plan/`, `README.md`, and `.gitignore` created; approval pending |

## Phase 1 evidence ledger

The Phase 1 ledger below preserves the original vertical slice evidence and historical statuses. Its API, governance, Iceberg and frontend statuses have been updated using the integrated test evidence that followed.

| Phase 1 item | Status | Evidence |
|---|---|---|
| P1-LOCK dependency lock and isolated environment | PASS | `backend/uv.lock`, `frontend/package-lock.json`; final `scripts/setup.ps1` replay and current npm peer warnings recorded in `docs/evidence/integration.md` |
| P1-INGEST CSV/JSON parsing, limits and raw hash | PASS | T01 cases and content-addressed raw bytes in `tests/test_quality_pipeline.py` |
| P1-QUALITY V3 sales profile, dedupe and candidate export | PASS | T02/T03 sales v1/v2 and customer fixtures; 18 tests pass; demo output recorded |
| P1-API authenticated HTTP upload and run | PASS | `docs/evidence/integration.md`; actual HTTP and browser workflows |
| P1-ICEBERG real publication and history | PASS | `docs/evidence/integration.md`; real PyIceberg snapshots, history, comparison and export |
| P1-GOVERNANCE approval and durable workflow | PASS | `docs/evidence/integration.md`; durable decisions and approved resume in a separate worker process through real Iceberg publication |
| P1-FRONTEND integrated dashboard | PASS | `docs/evidence/integration.md`; lint, typecheck, production build, standard Playwright workflow and provider-outage Playwright workflow passed |

## Remaining documentation gate
The source-derived [interface inventory](docs/components/as-built-inventory.md) lists routes, physical tables and literal events. The [release element records](docs/components/rebrand-elements.md) preserve the 37-question structure for the changed components. A field-by-field review of every individual endpoint, table, event, model role, scheduled job and deployment resource remains PARTIAL. The component-level mapping is in `ELEMENT_RECORDS.md`.

## Challenge gate
Desktop Codex for all code changes; actual execution and retest; screenshot with prompt and result, hide secrets; form additionally requests visible date/time and max 10MB. Same account email, one entry, 1–2 sentences, deadline 27 Dec 2026 23:59 IST. Optional sample CSV task is not mandatory; demonstrate actual counts. No guaranteed reward.
