# Final VeriForge AI handover

This is historical evidence. Use the [current final acceptance report](final-migration.md) and [manual walkthrough](../runbooks/manual-handover.md) for the standalone release workspace and current commands.

This is a local MVP handover. The [manual walkthrough](../runbooks/manual-handover.md) covers setup, sign-in, synthetic samples and every workspace screen. Earlier [release evidence](rebrand-release.md) and [security evidence](rebrand-security.md) remain available.

## Security review

| Earlier finding | Resolution |
|---|---|
| B310, local provider URL | The local API opener disables redirects and environment proxies. Both Ollama clients also disable redirects and environment proxies. A loopback server test verifies a redirect is rejected without contacting its target. |
| B608, numeric verification SQL | Numeric Arrow columns are projected by position into a fixed relation and column name. SQL is constant. A test uses a hostile field name and verifies a sentinel table remains unchanged. |
| B112, Silver recovery | A structured warning records run ID, operation ID and exception type. Exception contents are excluded. Recovery remains blocked for review. |
| B112, Gold recovery | The corresponding Gold failure is recorded with the same redaction. A test verifies both failure paths retain the recovery state. |

Programmatic Alembic migrations no longer reconfigure process logging. This also prevents migration setup from disabling the worker logger. The scope remains loopback-only and no external model calls are required.

The demo also exposed warnings about unregistered checkpoint types. Both SQLite checkpoint savers now use an explicit allowlist of the application's typed workflow records. A test verifies that an unlisted Pydantic type is not revived. Approval and restart tests passed with this change.

## Accessibility

The upload picker now has a visible keyboard focus indicator and an accessible description. Login errors identify the affected field. Pending login, upload and approval actions announce progress. Scrollable contract, event and quality regions can receive keyboard focus and have accessible names. Browser tests scan populated dataset, approval, Lakehouse and quality screens and exercise the upload control with the keyboard.

Automated axe checks and keyboard tests cover sampled states. A full screen-reader and independent accessibility review remain outstanding.

## Privacy and Git

The release worktree is `.tooling/veriforge-handover` on branch `veriforge-handover`. It was created from the target's `origin/main` at `3c503e5db90c4b92fcbaf4f0c48d4e266d489d6d8fd77b176b3c3723f3c42f1a` using SHA-256 Git objects. The older local release branch contains commits with the previously configured personal author email. It is preserved locally and should not be pushed. The handover branch uses a generic release identity for its new commit.

Run `git rev-parse HEAD` for the final commit identifier and `python scripts/check-release-privacy.py --commit-range origin/main..HEAD` to check the new commit identity and tracked files. The scanner checks common credential patterns, private user paths, email addresses and generated or sensitive file types. It does not establish that arbitrary binary images contain no personal information. The curated screenshots use synthetic data and were visually reviewed in the earlier release.

The proposed push command, from the original project folder, is

```powershell
git -C .tooling/veriforge-handover push origin veriforge-handover:main
```

First recheck `git ls-remote origin refs/heads/main` and the branch divergence from the handover folder. The command is a normal fast-forward push. It was not executed.

## Verification results

The following checks ran locally on 25 December 2026 in the SHA-256 handover worktree. Generated logs and runtime state stayed outside the release commits.

| Check | Result |
|---|---|
| `backend/.venv/Scripts/python.exe -m ruff check backend tests scripts` | Exit 0, 0.18 s |
| `backend/.venv/Scripts/python.exe -m ruff format --check backend tests scripts` | Exit 0, 0.17 s, 66 files formatted |
| `backend/.venv/Scripts/python.exe -m pytest -q` | Exit 0, 91 passed, 9 PyIceberg warnings, 88.86 s wall time |
| `npm run lint`, `npm run typecheck`, `npm run build` in `frontend` | All exit 0 |
| `npm run test:e2e` in `frontend` | Exit 0, 3 passed, 3 opt-in tests skipped, 34.3 s reported |
| `LAKEGUARD_E2E_PROVIDER_OUTAGE=1` with `npm run test:e2e -- e2e/provider-outage.spec.ts` | Exit 0, 1 passed, 14.9 s reported |
| `bandit -r backend/lakeguard backend/migrations -f json` | Exit 0, 0 findings, 1.11 s |
| `pip-audit --path backend/.venv/Lib/site-packages --skip-editable --format json` | Exit 0, no known vulnerabilities reported, editable project excluded |
| `npm audit --json` in `frontend` | Exit 0, 0 reported vulnerabilities |
| `pip-licenses --python backend/.venv/Scripts/python.exe --format json --with-urls` | Exit 0, 80 distributions. Some license fields are absent. The npm lock has 446 package entries with license metadata. Metadata does not establish license compatibility. |
| `python scripts/check-release-hygiene.py --history` | Exit 0, no matches in the scanned file list and local Git patches |
| `python scripts/check-release-privacy.py` | Exit 0, 0 findings |
| `python scripts/check-doc-links.py` | Exit 0, 61 Markdown files, 0 broken relative links |
| `scripts/start-dev.ps1` and `scripts/stop-dev.ps1` | Exit 0, API health and web login both HTTP 200, 4.33 s for startup, checks and shutdown |

The full backend run includes upload validation, authentication and CSRF, dataset admission, typed proposal policy, checkpoint recovery, crash injection, backup and Gold publication tests. The redirect test uses local synthetic servers. The browser run covers sampled accessibility states and keyboard focus. No real model was called in these checks.

The nine PyIceberg warnings report an initial delete that matches no records. The real snapshot and historical-query tests passed. The locked frontend dependencies still report an ESLint peer-range warning during installation. Lint, type checking and the production build passed with the lockfile.

## Fresh deterministic demonstration

`backend/.venv/Scripts/python.exe -m lakeguard.demo --provider rules --summary` exited 0 in 4.73 s. The application printed the following synthetic result at 2026-12-25 16:49:16 IST.

```text
Sales v1: raw 10 | duplicates removed 2 | missing rows 1 | quarantined 1 | published 7 | Silver 674012447635717260
Sales v2: raw 8 | duplicates removed 0 | missing rows 0 | quarantined 0 | published 8 | Silver 3530925110443355988
Historical Silver: 7 rows | total 280.00
Current Silver: 8 rows | total 370.00
Gold 1421066191339331107 | Silver 674012447635717260 | total 280.00
Gold 8446529692227033800 | Silver 3530925110443355988 | total 370.00
Provider: rules
```

The demo generates new snapshot identifiers on each run. Its initial Iceberg overwrite emitted the expected unmatched-delete warning.

## Clean checkout verification

The SHA-256 release source commit `1f7e5099fb190fc6a71886e3be89ddd0027cf245558ad1316dc39739b4536497` was cloned locally with `git clone --no-hardlinks --local --branch veriforge-handover`. The clone reported `sha256` and the same commit. Its fresh `scripts/setup.ps1` run exited 0 in 131.23 s. The deterministic demo exited 0 in 8.01 s and returned 7 historical rows totaling 280.00 and 8 current rows totaling 370.00. Its new Silver snapshot IDs were `3352889177531354977` and `9147048739004150976`. Gold IDs were `2458060198635774917` and `7091792002811910309`.

The tested source tree and the original workspace's staged source tree matched across all 239 files using SHA-256 content hashes. The handover worktree was one commit ahead of the unchanged remote base at that point. The subsequent handover documentation update leaves application code and dependency locks unchanged.

## Remaining limits

The local MVP has no independent penetration test or complete assistive-technology certification. Remote CI, sustained capacity and production deployment remain unverified. Gold aggregation supports the documented sales contract. The earlier isolated checkout could not be removed because the environment blocked recursive deletion. Its ignored path is recorded in the [earlier release report](rebrand-release.md).
