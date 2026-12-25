# VeriForge AI final acceptance

The canonical release workspace is a standalone SHA-256 Git checkout. The current application uses the VeriForge package, configuration and catalog identity. Historical evidence retains its original identity. This is a local MVP, with loopback-only services and synthetic demonstration data.

## Verification performed

| Check | Result |
|---|---|
| Backend Ruff lint and format | Exit 0, 74 files checked |
| Full backend pytest | Exit 0, 97 passed, 9 warnings, 102.11 s reported by pytest |
| Frontend lint, typecheck and production build | All exit 0 |
| Browser E2E and accessibility | Exit 0, 5 passed, 1 skipped; provider-outage test run separately, 1 passed |
| Login visual comparison | Exit 0 against the Windows Playwright baseline |
| Local Ollama structured inference | Exit 0 using `qwen2.5:0.5b`; investigator 3032 ms, remediator 921 ms, reporter 516 ms, one attempt each |
| Python dependency audit | Exit 0, 79 audited, 1 editable project skipped, no known vulnerabilities |
| npm audit | Exit 0, no vulnerabilities reported |
| Bandit | Exit 1, three low-severity findings reviewed below |
| Dependency licenses | `pip-licenses` exit 0, 80 distributions; license metadata requires human review |
| Release privacy and Git-history hygiene scans | Exit 0 on the inspected release range |

The browser run exercised actual local services, including approval and synthetic data. The populated screenshots are genuine captures. Pending approval and mobile login captures use isolated synthetic review states as described in the [screenshot inventory](../portfolio/current/README.md). The visual baseline is Windows-specific.

## Guided demonstration

The canonical workspace contains the synthetic sales dataset and two successful runs. The first required a human approval in the browser. Repeating the guided commands reused the existing runs. The isolated challenge command also succeeded at 2026-12-25 17:38 IST, with 26 selected tests passed and one warning.

| Version | Raw | Duplicates removed | Missing rows | Quarantined | Published | Silver snapshot | Gold snapshot | Gold total |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|
| v1 | 10 | 2 | 1 | 1 | 7 | 4563452313261196166 | 4738800297621877322 | 280.00 |
| v2 | 8 | 0 | 0 | 0 | 8 | 8805572948441130626 | 6452558551832532015 | 370.00 |

Snapshot IDs above belong to that isolated execution. A later execution creates its own IDs. Historical Silver queries returned 7 rows and 280.00, and the current query returned 8 rows and 370.00. The rules provider is deterministic and does not constitute model inference. The separate Ollama check above used real local inference.

## Security and compatibility

Bandit reported B404 for importing `subprocess` and B603 at two calls in `backend/veriforge/challenge.py`. Both calls use the running Python executable, fixed argument lists and the default non-shell execution mode. No user-supplied command or shell is involved. The findings remain visible for review. PyIceberg warnings arise when an overwrite attempts to delete from a newly created empty table. The tests verify resulting snapshots and data. Frontend installation may report the existing ESLint peer-range warning.

The release uses a generic local commit identity. The privacy scanner checks tracked text and commit identities for common secrets and private paths. It cannot prove arbitrary binary content is private-data-free. Screenshot content was visually reviewed using synthetic data. Runtime files and bootstrap credentials remain ignored. Legacy checkpoint, catalog and snapshot identifiers are retained only where required for recovery, as detailed in [naming and compatibility](../branding.md).

## Checkout and publication

The checkout uses locked Python and npm dependencies. A separate local SHA-256 clone ran `scripts/setup.ps1` and `npm run typecheck` before any Next.js build, both with exit 0 in 167.33 s combined. Installation initially retried a PyPI connection and completed. The clone then started successfully, returned HTTP 200 from the API readiness and web endpoints, and ran the deterministic demo with exit 0. The clone was stopped and the canonical services restarted. This smoke cycle took 23.94 s. The checkout used its own isolated runtime state.

Use `git rev-parse HEAD` for the exact release identifier and `git status --short --branch` for the current state. Remote CI has not been verified here. Publication uses a normal non-forced push to the configured VeriForge AI repository.

## Remaining limitations

- Local MVP readiness does not imply production readiness. Services bind to loopback and the operator secret is private local state.
- Sustained capacity and distributed deployment have not been verified. Gold aggregation supports the documented sales shape; other datasets can publish Silver.
- Automated accessibility checks cover sampled screens and states. Independent screen-reader review remains outstanding.
- Remote GitHub Actions results and Google Antigravity UI execution have not been verified locally. Both editors can open the same workspace and run the documented PowerShell commands.
- Local Ollama inference depends on the installed model and available resources. The default rules provider works without a model.
