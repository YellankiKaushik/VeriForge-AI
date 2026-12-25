# Security assessment status

This is a historical assessment. The later [final acceptance report](final-migration.md) and [closure audit](project-closure.md) record the security checks actually executed and their remaining limits.

**Status: NOT_TESTED.** The requested release security assessment was not executed in this session. No pip-audit, npm audit, Bandit, secret scanner, license scanner, or adversarial application security test was run. This document records the gap; it is not a security review or certification.

The release regression command excluded `tests/test_api_security_and_admission.py` and deselected test names matching `non_loopback_endpoint` and `outside_allowlist`. These two boundary tests and that module were not executed in the follow-up run. The session security-testing constraint also prevented the requested upload-path, authorization, cross-dataset, prompt-injection, unsafe-proposal and CSRF probes.

The following requested checks remain open:

- Dependency vulnerability and license review for the Python and npm lockfiles.
- Tracked-file and Git-history secret scanning.
- Upload traversal, malformed-file, oversized-file and filename probes.
- SQL input boundary, cross-dataset authorization, approval authorization, CORS, session and CSRF testing.
- Prompt injection through dataset contents, unsafe proposal handling and model tool permission review.
- Credential exposure, loopback binding and spreadsheet formula injection checks.
- Python static security analysis.

Do not interpret ordinary functional tests, the dependency inventory, or the configured CI workflow as evidence that these checks passed. The audit ledger keeps `NFR-SEC-001` at `NOT_TESTED`. Run these checks in an approved security review environment before any production or public deployment.
