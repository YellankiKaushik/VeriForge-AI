# ADR-001: Modular backend with a separate worker

- **Status:** Accepted and implemented
- **Date:** 2026-12-24
- **Decision owner:** Maintainer

## Context

LakeGuard is a local, single-operator system. The V3 target separates HTTP admission, background execution, domain policy, and the browser without requiring a distributed deployment.

## Decision

Use a modular Python backend, one API process, one separately started worker process, and a Next.js frontend. Keep domain schemas and ports in LakeGuard-owned modules. The API admits and records commands; it does not run ETL. Keep one integration owner for shared schemas, migrations, lockfiles, and merges.

## Consequences

This keeps deployment local and makes side-effect boundaries reviewable. It limits scale to one host and requires worker liveness, OS locking, and durable queue recovery to be tested. No feature module is considered implemented by this ADR.

## Evidence and review

Consistent with the supplied V3 specification and the small local target. Native API/worker integration, local startup and stop, durable queue processing, and browser flow are verified in `docs/evidence/integration.md`. Revisit only if scope moves to distributed workers or a hosted service.
