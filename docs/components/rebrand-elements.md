# VeriForge AI release element records

These records extend [ELEMENT_RECORDS.md](../../ELEMENT_RECORDS.md). The [interface inventory](as-built-inventory.md) provides route, table and event details. Evidence covers the tested local states.

| Question | Workspace | Dataset admission | Release checks |
|---|---|---|---|
| 01 Identity | `frontend/components/app-shell.tsx` and `frontend/app/` | `backend/lakeguard/api/app.py` | `scripts/check-release-hygiene.py` and `scripts/export-element-inventory.py` |
| 02 Purpose | Navigate real operator data | Admit one active run per dataset | Inventory interfaces and check release hygiene |
| 03 Owner | Frontend maintainer | API maintainer | Integration maintainer |
| 04 Responsibility | Render status, actions and navigation | Validate ownership and persist jobs | Report source-derived records and pattern matches |
| 05 Boundary | Browser calls same-origin API | Operator and CSRF dependencies | Read-only inspection of local source and history |
| 06 Inputs | Route, session, API response | Dataset, upload, contract, idempotency key | Git file list, patches, OpenAPI, SQLite DDL |
| 07 Outputs | Accessible HTML and feedback | Run response or conflict | Inventory and scan status |
| 08 Dependents | Next.js routes | Worker and scheduler | Release review |
| 09 Dependencies | React, Next.js, Tailwind, Lucide | FastAPI, SQLAlchemy, SQLite | Python standard library, Git, application schema |
| 10 Owned data | In-memory UI state | Run, job, event and audit rows | Generated Markdown inventory |
| 11 Interface | Existing workspace routes | `POST /api/v1/datasets/{dataset_id}/runs` | Script command line |
| 12 Runtime | Browser with local API | API process | Manual release invocation |
| 13 Configuration | Local API origin | Queue limit and database settings | Repository root and `--history` |
| 14 Controls | Session controls and visible focus | Ownership, fingerprint and active-run checks | Match labels without secret values |
| 15 Permissions | Operator session for mutations | Operator and CSRF dependencies | Local repository read access |
| 16 Data handling | No bootstrap secret in browser storage | Persist identifiers and source references | No matched secret values printed |
| 17 Concurrency | Drawer focus managed in browser | SQLite unique active-run index | Read-only scan |
| 18 Idempotency | API mutation keys | Fingerprint and request ledger | Deterministic inventory from current source |
| 19 Dependency failure | Error and retry states | Transaction rolls back on conflict | Nonzero result on scan failure |
| 20 Crash | Reload API-backed state | SQLite transaction protects admission | Rerun scripts |
| 21 Timeout | API failure shown to operator | Existing database busy timeout | No custom script timeout |
| 22 Retry | Refresh or sign in again | Same request key or retry after active run | Repeat after changes |
| 23 Monitoring | Status and error announcements | Run and audit events | Console output and exit status |
| 24 Health evidence | Browser and axe checks | Boundary tests and full suite | Local scan and generated inventory |
| 25 Alerts | No external alerts | No external alerts | No external alerts |
| 26 Performance target | No measured target | Existing bounded queue | No measured target |
| 27 Tested capacity | Synthetic responsive review | Existing bounded concurrency tests | Current tracked repository |
| 28 Scaling | Local workspace | Single local SQLite writer at a time | Local command |
| 29 Tests | `frontend/e2e/` | `tests/test_api_security_and_admission.py` | Script execution in release review |
| 30 Deployment | Loopback Next.js | Loopback FastAPI | Local tooling |
| 31 Rollback | Restore prior source revision | No migration added | Regenerate from source |
| 32 Recovery | Sign in and reload | Worker recovery remains unchanged | Rerun read-only checks |
| 33 Runbook | [Local development](../runbooks/local-development.md) | [Local development](../runbooks/local-development.md) | [Release evidence](../evidence/rebrand-release.md) |
| 34 Limitations | Automated accessibility checks cover sampled states | No distributed admission | Pattern scans miss unknown formats |
| 35 Technical debt | Full manual accessibility review | Existing single-host model | Full secret and license review |
| 36 Decisions | [ADR 006](../adr/ADR-006-nextjs-ui.md) | [ADR 002](../adr/ADR-002-sqlite-state-ownership.md) | [Branding exceptions](../branding.md) |
| 37 Open questions | Additional assistive technology testing | Sustained load remains unmeasured | Remote CI and expanded security review |
