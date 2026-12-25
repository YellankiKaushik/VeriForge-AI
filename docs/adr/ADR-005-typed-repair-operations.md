# ADR-005: Typed repair operations only

- **Status:** Accepted and implemented
- **Date:** 2026-12-24
- **Decision owner:** Maintainer

## Context

Data-derived text and model output are untrusted. Agents must not directly publish or execute arbitrary code.

## Decision

Models may return typed diagnoses, reports, and allowlisted repair operations that cite known rule and column IDs. Deterministic policy owns routing and authorization. A separate deterministic executor simulates and verifies each candidate. Reject extra fields, unknown references, oversized outputs, arbitrary SQL, shell, filesystem writes, and model-supplied credentials.

## Consequences

The operation set is narrower than open-ended remediation. Unsupported or ambiguous issues remain blocked for an operator. This boundary applies even when a provider returns schema-valid output.

## Evidence and review

The original Pydantic spike validated allowed fields and rejected an extra `sql` field without a model request. The implemented operation schemas and deterministic executor are in `backend/lakeguard/agents/schemas.py`, `backend/lakeguard/agents/runtime.py`, and `backend/lakeguard/orchestration/graph.py`. `tests/test_agent_runtime.py` and `tests/test_governance_api.py` exercise typed-output validation, policy classification and rejection of invalid remediation references. The local real-model role execution and provider-fallback evidence is in `docs/evidence/runtime-release.md`. The separate release security assessment, including adversarial prompt-injection testing, remains NOT_TESTED; these functional tests do not replace it.
