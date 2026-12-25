# ADR-006: Next.js operator UI

- **Status:** Accepted and implemented
- **Date:** 2026-12-24
- **Decision owner:** Maintainer

## Context

The product needs accessible operator workflows for runs, approvals, reports, and real Iceberg history. ETL Genie uses a small Streamlit demo with no authentication or backend contract.

## Decision

Use Next.js App Router with TypeScript and a same-origin API boundary. Candidate baseline is Node 24.16.0, Next.js 16.5.3, and React/React DOM 19.3.1. Generate an exact npm lockfile and verify the app build before calling the frontend foundation complete.

## Consequences

This provides a typed, testable product UI but adds a separate package and build. Next.js must stay on a patched supported release. The UI never owns counts or reports and never displays optimistic approval success.

## Evidence and review

The npm registry reported 16.5.3 as latest and confirmed Node >=20.9.0 and React 18/19 peer compatibility. The lockfile, lint, typecheck, production build and local Playwright workflow have since passed. See `docs/evidence/integration.md` for tested routes and current scope.
