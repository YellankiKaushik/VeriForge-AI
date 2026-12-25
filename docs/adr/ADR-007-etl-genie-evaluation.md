# ADR-007: Do not reuse ETL Genie implementation

- **Status:** Accepted
- **Date:** 2026-12-24
- **Decision owner:** Maintainer

## Context

ETL Genie was requested for a pinned, timeboxed evaluation as a possible source of reusable code.

## Decision

Do not copy or embed its implementation. Assemble the frameworks from the LakeGuard V3 architecture and use ETL Genie only as a conceptual sequential-pipeline reference.

## Consequences

LakeGuard owns its contracts and safety boundaries. No upstream source notice is required for source code that is not copied. Keep the isolated review checkout and its MIT license for provenance; if substantial code is ever reused, preserve its license and attribution and re-review the copyright discrepancy.

## Evidence and review

Pinned commit `9759aadb92eda4471264f75687b91ca77d1ad508` has a fixed sales schema, process-global run state, a shared working CSV, no checkpoint or approval, no Iceberg integration, unpinned requirements, no tests, and unsafe upload path construction in the Streamlit UI. Its synthetic CLI baseline passed only after setting UTF-8 console encoding. The checked-in MIT file says Copyright 2026 Ria while README credits Nithya A.
