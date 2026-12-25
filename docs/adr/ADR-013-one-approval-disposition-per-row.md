# ADR-013: One approval disposition for each affected source row

- **Status:** Accepted and implemented
- **Date:** 2026-12-24
- **Decision owner:** Integration owner

## Context

A source row can violate more than one contract rule. An approval operation must still describe exactly one disposition for that source ordinal and remain independently verifiable after a worker resumes.

## Decision

Group pending row ordinals into the proposal in deterministic order and assign one matching violation rule as the row's disposition reference. Keep all violation evidence in the quality report. Approval validation rejects duplicate, unknown or mismatched ordinals. The worker rechecks the approved ordinal set and verifies that the chosen rule remains present before quarantining the row.

## Consequences

The proposal and worker operate on a disjoint ordinal set. The complete violation list remains visible for human review. A selected rule identifies the review reason and does not remove any other recorded violation from the report.

## Evidence

`tests/test_governance_api.py::test_multiple_violations_on_one_row_have_one_approval_disposition` exercises a row with two field violations and confirms one valid approval disposition. The entire suite result is recorded in `docs/evidence/integration.md`.
