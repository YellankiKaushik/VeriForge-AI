# VeriForge AI release verification

This is historical release evidence. Use the [final handover](final-handover.md) for the current worktree, verification results and proposed push command. The older release branch should remain local.

**Date** 25 December 2026. All data used for this review is synthetic. The historical [local release report](final-release.md) remains unchanged.

## Baseline and Git

The original working tree was clean on `main` at `0428bc56ff67b0c9f86fb47412e184c33b8ca0b4`, with no configured remote or upstream. The target repository's `main` was read at `3c503e5db90c4b92fcbaf4f0c48d4e266d489d6d8fd77b176b3c3723f3c42f1a`. The target uses SHA-256 Git objects and the original checkout uses SHA-1. A normal fetch into the original checkout failed with an object-format mismatch.

An isolated local SHA-256 checkout in `.tooling/veriforge-release-checkout` preserves the target history, license and CI checkout steps. The target and original baseline shared 165 identical files. The target additionally contained LICENSE and a CI fix. The original checkout contained four additional files. No external push was performed.

## Changes

The public workspace, API title, export filename, demo heading, setup messages and documentation use VeriForge AI. Stable imports, environment variables, persisted graph and catalog identifiers remain compatible. See [branding exceptions](../branding.md). The operator shell, forms, tables, status indicators and page layouts use shared light tokens and an original geometric mark. The run list supports filtering loaded records. Verified quality reports support an explicit snapshot preview and CSV export through the existing authenticated export endpoint.

During review, a conflicting active dataset run could produce a 500 before the commit handler. Admission now returns 409 and rolls back. The run list also refreshes during verification and retry states. The audit UI hides the session identifier in the resource display.

## Visual review

Before images were captured from the original UI without an operator session. Several pages therefore show empty or unavailable states. The original populated [portfolio](../portfolio/) remains preserved. After images come from the running application with a synthetic sales dataset, a pending approval and two published versions. The comparison is opened in the Lakehouse captures and the verified preview is opened in quality captures.

| Screen | Before | After width in pixels |
|---|---|---|
| Sign-in | [Before](../portfolio/before-lakeguard/login.png) | [1440](../portfolio/veriforge/login-1440.png) · [1280](../portfolio/veriforge/login-1280.png) · [390](../portfolio/veriforge/login-390.png) |
| Overview | [Before](../portfolio/before-lakeguard/overview-1440.png) | [1440](../portfolio/veriforge/overview-1440.png) · [1280](../portfolio/veriforge/overview-1280.png) · [390](../portfolio/veriforge/overview-390.png) |
| Data sources | [Before](../portfolio/before-lakeguard/datasets-1440.png) | [1440](../portfolio/veriforge/datasets-1440.png) · [1280](../portfolio/veriforge/datasets-1280.png) · [390](../portfolio/veriforge/datasets-390.png) |
| Dataset detail | No populated capture | [1440](../portfolio/veriforge/dataset-1440.png) · [1280](../portfolio/veriforge/dataset-1280.png) · [390](../portfolio/veriforge/dataset-390.png) |
| Data quality | [Before](../portfolio/before-lakeguard/quality-1440.png) | [1440](../portfolio/veriforge/quality-1440.png) · [1280](../portfolio/veriforge/quality-1280.png) · [390](../portfolio/veriforge/quality-390.png) |
| Pipeline runs | [Before](../portfolio/before-lakeguard/runs-1440.png) | [1440](../portfolio/veriforge/runs-1440.png) · [1280](../portfolio/veriforge/runs-1280.png) · [390](../portfolio/veriforge/runs-390.png) |
| Run detail | No populated capture | [1440](../portfolio/veriforge/run-1440.png) · [1280](../portfolio/veriforge/run-1280.png) · [390](../portfolio/veriforge/run-390.png) |
| Agent operations | [Before](../portfolio/before-lakeguard/agents-1440.png) | [1440](../portfolio/veriforge/agents-1440.png) · [1280](../portfolio/veriforge/agents-1280.png) · [390](../portfolio/veriforge/agents-390.png) |
| Approval inbox | [Before](../portfolio/before-lakeguard/approvals-1440.png) | [1440](../portfolio/veriforge/approvals-1440.png) · [1280](../portfolio/veriforge/approvals-1280.png) · [390](../portfolio/veriforge/approvals-390.png) |
| Lakehouse | [Before](../portfolio/before-lakeguard/lakehouse-1440.png) | [1440](../portfolio/veriforge/lakehouse-1440.png) · [1280](../portfolio/veriforge/lakehouse-1280.png) · [390](../portfolio/veriforge/lakehouse-390.png) |
| Audit events | [Before](../portfolio/before-lakeguard/audit-1440.png) | [1440](../portfolio/veriforge/audit-1440.png) · [1280](../portfolio/veriforge/audit-1280.png) · [390](../portfolio/veriforge/audit-390.png) |
| Settings | [Before](../portfolio/before-lakeguard/settings-1440.png) | [1440](../portfolio/veriforge/settings-1440.png) · [1280](../portfolio/veriforge/settings-1280.png) · [390](../portfolio/veriforge/settings-390.png) |

Visual capture used `LAKEGUARD_VISUAL_PHASE=after` and `npm run test:e2e -- e2e/visual-review.spec.ts` from frontend. The test checks headings, authenticated context and horizontal document overflow at 1440×900, 1280×800 and 390×844. It waits between viewport passes to respect the local API read limit. Screenshots were inspected for layout, navigation, readability and action placement. Automated checks do not establish full accessibility conformance.

The populated workflow covers registration, upload, proposal review, publication, snapshot comparison and preview. The browser workflow also exercises edited, approved and rejected proposals. Empty and failed API responses are exercised separately in `frontend/e2e/workspace-states.spec.ts`. Detail pages retain a heading during loading and errors after the state review exposed the missing headings. Sign-in failure and every individual screen's loading transition were not manually inspected.

| Screen | Populated interaction | Empty state | Error state |
|---|---|---|---|
| Sign-in | Real operator session | Initial form reviewed | NOT_TESTED |
| Overview | Real counts and links | Tested with empty API fixture | Tested with failed API and recovery |
| Data sources | Registered and uploaded synthetic source | Tested with empty API fixture | Tested with failed API |
| Dataset detail | Uploaded and queued a run | Requires a registered source | Tested with failed API |
| Data quality | Opened verified snapshot preview | Tested with empty API fixture | Tested with failed API |
| Pipeline runs | Filtered status and opened detail | Tested with empty API fixture | Tested with failed API |
| Run detail | Opened recorded report and timeline | Requires a run | Tested with failed API |
| Agent operations | Viewed recorded roles and fallback | Tested with empty API fixture | Tested with failed API |
| Approval inbox | Edited, approved and rejected proposals | Tested with empty API fixture | Tested with failed API |
| Lakehouse | Compared Silver snapshots and viewed Gold lineage | Tested with empty API fixture | Tested with failed API |
| Audit events | Viewed recorded events | Tested with empty API fixture | Tested with failed API |
| Settings | Viewed provider state during outage test | NOT_TESTED | Tested with failed API |

The fixture responses above are used only in browser tests. The populated captures and workflow use the running backend and synthetic source files. Desktop and mobile table overflow is handled with scrollable regions.

## Demo

`backend\.venv\Scripts\python.exe -m lakeguard.demo --provider rules --summary` exited 0 in 6.27 seconds at 16:24:13 IST. The exact standard output is in [veriforge-demo.txt](veriforge-demo.txt). The [challenge handoff](challenge-handoff.md) includes the test results and capture instructions. The rules provider performs no model inference. Earlier [runtime evidence](runtime-release.md) records actual local Ollama execution separately.

## Security and limitations

The [security review](rebrand-security.md) records the audit commands and findings. Bandit reported four findings. The local API redirect behavior needs additional hardening before public deployment. Remote CI has not been executed. Sustained capacity and production deployment remain unverified. Gold aggregation supports the documented sales contract shape only. Backup restoration requires the original absolute data-root path. Browser accessibility results cover sampled states and automated checks.

## Release acceptance

| Area | Status | Evidence |
|---|---|---|
| Public branding | PASS | UI, API, demo and [exception inventory](../branding.md) |
| Compatibility | PASS | Backend regression and browser publication workflow |
| Sign-in | PASS | Actual bootstrap session and three captures |
| Overview | PASS | Actual dataset and run counts, three captures |
| Data sources | PASS | Register, upload and dataset detail captures |
| Dataset detail | PASS | Upload and queue workflow |
| Data quality | PASS | Report and authenticated snapshot preview |
| Pipeline runs | PASS | Status filtering and detail navigation |
| Run detail | PASS | Verified report and navigation |
| Agent operations | PASS | Recorded role results and fallback test |
| Approval inbox | PASS | Edit, approve and reject browser workflow |
| Lakehouse | PASS | Silver and Gold history and comparison |
| Audit events | PASS | Recorded events rendered in visual review |
| Settings | PASS | Provider status and outage workflow |
| Responsive review | PASS | Three viewport captures and overflow assertions |
| Accessibility | PARTIAL | Automated axe and keyboard checks cover sampled states |
| README and event | PASS | [README](../../README.md), [event notes](../event.md) |
| Documentation links | PASS | `python scripts/check-doc-links.py` exited 0, 58 Markdown files, 0 broken relative links |
| Screenshots | PASS | Genuine images in the visual matrix |
| Regression | PASS | Commands and results below |
| Clean checkout | PASS | Isolated locked setup, demo, build, browser workflow and startup |
| Git hygiene | PARTIAL | Local and target history pattern scans, remote format reconciliation |
| Security assessment | PARTIAL | Four Bandit findings and limited review scope |
| Challenge demo | PASS | [Actual command output](veriforge-demo.txt) |

## Regression results

All commands ran on 25 December 2026 in the local Windows workspace. The frontend commands ran from `frontend`. Durations are measured wall time unless the test runner reports its own duration.

| Command | Exit | Result |
|---|---:|---|
| `python -m ruff check backend tests scripts` | 0 | 0.24 s, all checks passed |
| `python -m ruff format --check backend tests scripts` | 0 | 0.18 s, 64 files formatted |
| `python -m pytest tests -q` | 0 | 102.10 s, 84 passed, 9 warnings, no deselections |
| `npm run lint` | 0 | 6.30 s |
| `npm run build` | 0 | 6.91 s |
| `npm run typecheck` | 0 | 2.94 s |
| `npm run test:e2e` | 0 | 34.11 s, 3 passed, 3 opt-in tests skipped |
| `LAKEGUARD_E2E_PROVIDER_OUTAGE=1` with `npm run test:e2e -- e2e/provider-outage.spec.ts` | 0 | 22.80 s, 1 passed |
| `LAKEGUARD_VISUAL_PHASE=after` with `npm run test:e2e -- e2e/visual-review.spec.ts` | 0 | 2 passed in 2.5 min |
| `python scripts/check-release-hygiene.py --history` | 0 | 234 listed files, no matches for the scanned patterns |

The standard browser tests include axe checks on sampled screens and keyboard focus return for the mobile drawer. Browser tests emitted a `NO_COLOR`/`FORCE_COLOR` warning. The historical 75-test selection and historical model results remain separate from the full-suite result here. The rules demo does not execute an LLM. See [security checks](rebrand-security.md) for dependency and static-analysis results.

The nine PyIceberg warnings report an unmatched delete during initial overwrite of an empty table. The publication and historical-query tests passed. The warning is retained because this is expected for the first overwrite. Frontend installation also reports an ESLint peer-range warning for the locked ESLint version and the Next.js plugin. Lint, type checking and the production build passed with those locks. The peer mismatch remains a maintenance risk.

## Isolated checkout

The local SHA-256 candidate `4f112516aca8bd3b12aff1b7d4aa2d6086ca3a89edd7d50d70f2b2ff6211bf2f` was cloned with `git clone --no-hardlinks --local` into an isolated temporary directory. No application state was copied. `scripts\setup.ps1` exited 0 in 73.72 s, the rules demo exited 0 in 13.16 s, `npm run build` exited 0 in 8.64 s and `npm run test:e2e` exited 0 in 31.31 s. The demo returned the expected 280.00 and 370.00 totals with new snapshot IDs. Starting the services returned HTTP 200 for the web and API health endpoints in 5.27 s. The stop script confirmed worker, API and web shutdown. Next.js generated a change to `frontend/next-env.d.ts` during development, which was confined to the temporary checkout.

The temporary checkout was fast-forwarded to `d7715a8c2e1000ee9e1785cbb7657c564038db40c62a8827a029a2ae56c3a357` for the detail-heading and browser-state-test changes. From that checkout, `npm run lint`, `npm run build`, `npm run typecheck` and `npm run test:e2e` all exited 0 in 10.25 s, 7.76 s, 4.05 s and 40.18 s respectively. The browser suite passed 3 tests and skipped 3 opt-in tests. The final release changes after this source commit are documentation only. Dependency locks and startup scripts were unchanged.

The temporary checkout was fast-forwarded to the final documentation revision and its link and history-pattern checks passed. Its working tree was clean. The execution environment blocked the requested recursive removal by policy. The ignored directory `var/clean-checkout-eecf34d159d6440f90c199e35ecce682` remains locally and contains generated synthetic state and a bootstrap secret. Remove only that directory manually when it is no longer needed. No application services were listening on ports 3000 or 8000 after shutdown.

## Git handoff

The SHA-256 branch `veriforge-release` tracks `origin/main` in `.tooling/veriforge-release-checkout`. The remote was rechecked with `git ls-remote origin refs/heads/main` and remained at the baseline target commit. The release branch was a fast-forward descendant with zero commits behind. The original SHA-1 workspace retains its separate local history. Use the SHA-256 checkout for any future approved push.

```powershell
git -C .tooling/veriforge-release-checkout push origin veriforge-release:main
```

This command was not run. A new remote commit could change the divergence and should be checked before pushing.

## Run and handoff

From the repository root run `.\scripts\setup.ps1`, then `.\scripts\start-dev.ps1`. Open http://127.0.0.1:3000. Stop with `.\scripts\stop-dev.ps1`. The demo command is shown above. Capture the actual Codex prompt and result with the visible date and time, under 10 MB, without personal information. The application gallery is separate from the submission screenshot. See [event handoff](../event.md).

Challenge submission is ready for the maintainer to capture and submit. Push readiness is limited to the documented local MVP and the SHA-256 release checkout. Production deployment is not ready. No push or deployment was performed.
