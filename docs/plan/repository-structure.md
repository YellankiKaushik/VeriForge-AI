# Repository structure

This is the as-built local repository layout. Runtime databases, synthetic demo output, test browser artifacts, local environment files and model files live under ignored paths such as `var/`, `.venv/`, and `node_modules/`.

```text
.
├── AGENTS.md
├── README.md
├── CODEX_START.md
├── DEEP_TECHNICAL_ARCHITECTURE.md
├── IMPLEMENTATION_CONTRACTS.md
├── V3_ENGINEERING_SPEC.md
├── ELEMENT_RECORDS.md
├── AUDIT_TRACEABILITY.md
├── REVIEW_AND_RELEASE.md
├── backend/
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── migrations/versions/0001_initial_schema.py ... 0005_gold_publications.py
│   ├── veriforge/
│   │   ├── agents/ domain/ ingestion/ quality/
│   │   ├── api/ persistence/ jobs/ orchestration/
│   │   └── lakehouse/
│   └── lakeguard/ (historical checkpoint type compatibility only)
├── frontend/
│   ├── package.json
│   ├── package-lock.json
│   ├── app/ (overview, datasets, runs, approvals, quality, agents, lakehouse, audit, settings)
│   ├── components/ lib/ e2e/
│   └── playwright.config.ts
├── tests/
│   ├── fixtures/
│   ├── integration/
│   ├── unit/
│   └── test_*.py
├── docs/
│   ├── adr/ evidence/ plan/ runbooks/
├── scripts/
│   ├── setup.ps1 start-dev.ps1 stop-dev.ps1
│   └── check-local-model.py
└── phase0/experiments/phase0_spikes.py
```

## Dependency direction

`domain` contains typed contracts and report records. Ingestion and quality operate on source bytes and contracts. Persistence owns the operational database records and migrations. FastAPI admits commands and returns durable state. The worker owns run processing and coordinated publication. LangGraph checkpoints are stored through the local SQLite checkpointer. The Iceberg publisher owns real catalog reads, writes and reconciliation. The frontend calls the local API through its same-origin proxy and does not access the database or warehouse directly.

## Shared ownership

The integration owner retains domain and API schemas, migrations, Python and npm locks, fixture meanings, provider interface, publication intent protocol and cross-module tests. Runtime data and generated artifacts are local and ignored. Full per-component and per-interface answers to the 37-question template remain a documentation closeout task. Current status and evidence are linked in [AUDIT_TRACEABILITY.md](../../AUDIT_TRACEABILITY.md).
