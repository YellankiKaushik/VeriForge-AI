# ADR-009: Loopback-only, rules-first provider boundary

- **Status:** Accepted and implemented
- **Date:** 2026-12-24
- **Decision owner:** Maintainer

## Context

The user requested local-first operation and prohibited paid API use without approval. Current local model availability is uncertain.

## Decision

Bind application services to loopback only. Use rules mode by default. Keep model providers behind an adapter that receives redacted aggregates and returns typed data. Do not call a cloud API or automatically fall back to a paid model. Ollama remains optional until a local service and model are available and a synthetic provider smoke passes.

## Consequences

The platform can operate without a real model but cannot claim its advanced three-role LLM behavior. Operator-visible provenance must distinguish rules mode, stub mode, and actual provider calls.

## Evidence and review

The Phase 0 record documents the initial Ollama startup restriction and no-provider-call result. Later, Ollama 0.34.4 was started locally with cloud disabled, and the integrated synthetic demo completed actual calls with `qwen2.5:0.5b`. A separate OpenAI-compatible local adapter has test-double coverage only. No paid API or remote model call was made. See `docs/evidence/integration.md`.
