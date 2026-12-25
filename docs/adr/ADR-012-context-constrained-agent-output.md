# ADR-012: Constrain agent outputs to the current run context

- **Status:** Accepted and implemented
- **Date:** 2026-12-24
- **Decision owner:** Integration owner

## Context

Typed model output can still refer to an unknown issue, column, evidence item or table snapshot unless its schema and the returned value are checked against the current workflow input.

## Decision

Build each role's structured response schema using only the identifiers, operations, fields, counts and verified snapshot IDs available to that run. Validate the parsed response again with the role's Pydantic type and the runtime reference checks. The rules provider uses the same typed outputs. Raw rows are not placed in the agent context. Human policy and independent deterministic verification continue to govern mutations and publication.

## Consequences

Local providers receive a constrained output schema and the run's bounded aggregates. A provider that returns an invalid value or reference receives a recorded failure. The application does not infer a model success from the existence of a configured client. Local OpenAI-compatible endpoint support is limited to the standard chat completion JSON schema shape and has test-double evidence only.

## Evidence

`tests/test_agent_runtime.py` checks context-bound schema values and response validation. `docs/evidence/integration.md` records five successful actual Ollama role calls in one two-version synthetic workflow and distinguishes the rules fallback from model execution.
