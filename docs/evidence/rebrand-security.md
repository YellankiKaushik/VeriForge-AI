# Release security checks

This report preserves the earlier review. See the [final handover](final-handover.md) for the subsequent fixes and fresh Bandit results.

**Date** 25 December 2026. Local synthetic application only. This review is not a security certification.

| Check | Result |
|---|---|
| `pip-audit --path backend/.venv/Lib/site-packages --skip-editable --format json` | Exit 0, 80 installed distributions, 0 known vulnerabilities reported. Audit tool 2.10.1. Editable project excluded. |
| `npm audit --json` from frontend | Exit 0, 0 reported vulnerabilities at the time of the registry response. |
| `bandit -r backend/lakeguard -f json` | Exit 1, four findings. Bandit 1.9.4. Findings reviewed below. |
| `python scripts/check-release-hygiene.py --history` | Exit 0, no matches for the listed private-key, GitHub, OpenAI or AWS token patterns in listed files and local Git patches. Pattern scanning cannot detect all secrets. |
| `pip-licenses --python backend/.venv/Scripts/python.exe --format json --with-urls` | Exit 0, 80 distributions. The local project metadata has no license field. |
| npm lock license metadata | 446 package entries, none without a license value. Metadata inspection does not establish license compatibility. |
| `python -m pytest tests -q` | Exit 0, 84 passed. Includes upload path, malformed/oversized upload, session/CSRF, cross-dataset admission, approval and typed proposal tests. |

## Static findings

| Finding | Severity | Review and remaining action |
|---|---|---|
| B310, `agents/providers.py` | Medium | The configured local API origin is checked for HTTP loopback. The standard URL opener can follow redirects. A local endpoint could redirect a request outside that origin. Restrict redirects before any wider deployment and test the redirect boundary. Provider boundary changes were outside this release scope. |
| B608, `quality/verification.py` | Medium | The query interpolates a quoted column identifier. Contract field names are restricted to letters, digits and underscores, and the verifier doubles embedded quotes. The query targets an in-memory registered Arrow table. Review if the identifier source changes. |
| B112, `jobs/worker.py`, two sites | Low | Recovery catches exceptions and continues to other publications. Failed items remain for reconciliation, but the exception is not logged at these sites. Add operational diagnostics before sustained deployment. |

## Scope and limits

The existing test suite exercises local authentication, CSRF, upload validation, dataset ownership and allow-listed remediation operations. The source review found typed operations and deterministic policy checks. No independent penetration test, exhaustive prompt-injection assessment, OS ACL audit or public deployment review was performed. Dependency results reflect the advisory database at execution time. No automatic upgrades were applied.

CSV exports preserve source values. Spreadsheet applications may interpret cells beginning with formula characters. Treat exported files as untrusted data and import them as text. The preview renders values as text in the browser.

The target repository's existing Apache 2.0 license text was preserved. Third-party metadata does not replace a legal review. Historical [security evidence](security-assessment.md) remains unchanged and describes an earlier session.
