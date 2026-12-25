# ADR-010: Host-tested runtime and reproducible dependency locks

- **Status:** Accepted and implemented
- **Date:** 2026-12-24
- **Decision owner:** Maintainer

## Context

The V3 draft proposes Python 3.12 and Node 22, but the local host exposes Python 3.11.9 and 3.14.10, Node 24.16.0, and no Python 3.12 or `uv` executable.

## Decision

Use Python 3.11.9 as the initial tested backend target and Node 24.16.0 as the frontend host target. Pin exact Python versions in `pyproject.toml`/`uv.lock` and frontend versions in `package-lock.json`. The tested Python candidate is LangGraph 1.3.6, SQLite checkpointer 3.2.0, PyIceberg 0.12.0, PyArrow 26.0.1, DuckDB 2.0.1, FastAPI 0.168.4, Pydantic 2.14.4, SQLAlchemy 2.1.10, and Alembic 1.20.1. Frontend candidate is Next.js 16.5.3 and React 19.3.1.

## Consequences

Python 3.12 compatibility remains unverified; use 3.11 on this host until the selected lock is built and tested. Node 24 is above the candidate Next.js minimum. A real frontend install/build and lock generation remain Phase 1 gates.

## Evidence and review

Python imports and `pip check` passed in an isolated Python 3.11.9 environment. Npm metadata reports Next.js 16.5.3 requires Node >=20.9.0 and accepts React 19.3.1. The Phase 0 no-lock statement describes the initial check. The approved Python and npm lockfiles have since been generated and exercised with the integrated test/build suite documented in `docs/evidence/integration.md`.
