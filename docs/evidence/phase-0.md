# Phase 0 evidence — LakeGuard AI

**Evidence date:** 2026-12-24 UTC  
**Workspace:** `CODEX EVENT LUMA`  
**Phase status:** foundation experiments completed and approved for implementation
**Historical note:** the pending approval and `NOT_TESTED` statements below describe the end of the original Phase 0 investigation. Current implementation evidence is recorded in `docs/evidence/integration.md` and `AUDIT_TRACEABILITY.md`.

## Scope and instruction handling

Read all eight supplied engineering documents in full. `V3_ENGINEERING_SPEC.md` controls where it explicitly conflicts with earlier contracts. The documents distinguish target design from as-built facts; no implementation status was inferred from their plans or examples. The three separately attached files were copied over the same-named archive files; their SHA-256 hashes match the supplied copies.

The repository evaluation began at 2026-12-24 12:00:28 UTC and source review plus synthetic baseline completed by 12:22:25 UTC, inside the 45-minute limit. Only the repository's bundled synthetic CSV was processed. No service was exposed and no external model request was made.

## Local environment

| Item | Observed result | Evidence / limitation |
|---|---|---|
| OS | Windows NT 10.0.26300.0, 64-bit Node runtime | `Environment.OSVersion`; `node` reports `win32`, release `10.0.26300` |
| CPU | 16 logical processors | `node -p "require('os').cpus().length"`; WMI/CIM did not provide a physical model/core count |
| Memory | 23.7 GiB total; 11.5 GiB free at inspection | Node `os.totalmem()` / `os.freemem()` |
| GPU | NVIDIA GeForce RTX 4050 Laptop GPU; 6141 MiB total, 5920 MiB free; driver 617.71; compute capability 8.9 | `nvidia-smi --query-gpu=name,memory.total,memory.free,driver_version --format=csv,noheader` and `--query-gpu=compute_cap`; exit 0 |
| Disk | C: 99.5 GiB free, 375.2 GiB used | PowerShell `Get-PSDrive -Name C` |
| Git | 2.54.0.windows.1 | `git --version` |
| Python | 3.11.9 and 3.14.10 installed by full path; launcher `py -0p` says no registered Python | Windows `python` alias failed to start; using Python 3.11.9 explicitly works |
| Node / npm | Node 24.16.0; npm 11.9.0 | `node --version`, `npm --version` |
| Docker | CLI 29.9.2 installed; Docker Desktop Linux engine not running | `docker info` exit 1: missing `dockerDesktopLinuxEngine` named pipe |
| uv / Poetry / Conda | Not found on PATH | `Get-Command` inspection |
| Python 3.12 | Not installed | Architecture proposed 3.12; local compatible candidate is tested 3.11.9 |

`Get-CimInstance` was denied access to CIM resources, so Windows Management Instrumentation did not identify the CPU model or video controller. `nvidia-smi` supplied GPU details. No throughput or capacity benchmark was run.

## ETL Genie pinned review

- **Upstream:** `https://github.com/Nithya656/etl-genie`
- **Pinned commit:** `9759aadb92eda4471264f75687b91ca77d1ad508`
- **Commit date/subject:** 2026-06-22 22:57:17 +05:30, `Update author name in README.md`
- **Tree:** README, LICENSE, requirements, `agent.py`, `app.py`, `main.py`, `tools.py`, and four CSV fixtures; 3 commits; no test directory or test files.
- **License:** the checked-in license text is MIT, copyright `2026 Ria`. README credits `Nithya A.`. Preserve the exact license and attribution if any substantial portion is ever reused; the proposed foundation does not reuse its source code.
- **Dependencies:** ten direct dependencies, all unpinned: `langchain`, `langchain-ollama`, `langgraph`, `pandas`, `duckdb`, `pydantic`, `pyarrow`, `python-dotenv`, `streamlit`, `watchdog`.

### Static architecture and security findings

The source is a fixed-schema, single-process demonstration. `agent.py` builds a sequential LangGraph without a checkpointer or approval interrupt. It constructs a `ChatOllama` object at import time, but no code invokes it; the baseline is not a real LLM run. `tools.py` uses module-global mutable `run_stats` and a shared `data/_working.csv`, so overlapping runs can corrupt each other's state. It has no durable job state, publication protocol, or Iceberg integration.

The Streamlit upload handler forms a path from the supplied upload filename and writes directly to `data/` without containment validation. The reader also joins an unchecked filename to `data/`. The UI has no authentication boundary, upload-size enforcement, or symlink/path checks. The sample pipeline reads and rewrites CSV through pandas, does not preserve the original bytes or source ordinals, coerces some invalid values to zero, and quarantines duplicates before a separate `order_id` deduplication step. Output filenames use second-resolution timestamps. The repository has no tests.

**Reuse decision:** do not reuse ETL Genie code or UI. Its sequential workflow is a useful conceptual reference only. Assemble the established frameworks in the V3 architecture behind LakeGuard-owned typed ports and deterministic policy. This avoids inheriting its path handling, global state, hardcoded schema, and output semantics.

### Baseline execution

The first direct run had no LangGraph installed and exited 1 with `ModuleNotFoundError: No module named 'langgraph'`. After installing the repository's unpinned requirements into an isolated workspace virtual environment, the baseline first exited 1 because the Windows CP1252 console could not encode the `→` progress character. The same synthetic baseline succeeded with `PYTHONIOENCODING=utf-8`.

Observed successful run: 15 rows extracted, 4 quarantined, 11 written to Parquet, 3 reported issues. The program printed 0.4 seconds as its own run duration; this is its report output, not an independently measured benchmark. No LLM call occurred.

## Dependency compatibility evidence

The isolated environment uses Python 3.11.9. The open requirements from the pinned ETL Genie commit resolved to the versions below. Additional candidates were installed into that same isolated environment; no global Python packages were changed.

| Package | Tested version | Result |
|---|---:|---|
| Python | 3.11.9 | wheel/runtime path used for all Python spikes |
| LangGraph | 1.3.6 | interrupt checkpoint and separate-process resume passed |
| langgraph-checkpoint-sqlite | 3.2.0 | works with LangGraph 1.3.6 and `langgraph-checkpoint` 4.4.2 |
| langchain | 1.7.1 | imported in isolated environment |
| langchain-core | 1.9.6 | dependency of tested LangGraph/checkpoint stack |
| langchain-ollama | 1.2.0 | adapter imports; structured runnable construction passed, no inference call |
| PyIceberg | 0.12.0 | SQLCatalog/SQLite, overwrite, snapshots, properties, and historical scan passed |
| PyArrow | 26.0.1 | Iceberg write and historical scan passed |
| DuckDB | 2.0.1 | installed in baseline environment; no product query benchmark performed |
| pandas | 3.1.2 | installed; baseline run passed after UTF-8 console setting |
| python-dotenv | 1.2.4 | installed from upstream requirements |
| Streamlit | 1.69.0 | installed from upstream requirements; UI was not launched |
| watchdog | 7.1.1 | installed from upstream requirements; no watcher behavior was executed |
| Pydantic | 2.14.4 | structured synthetic schema validation and extra-field rejection passed |
| FastAPI | 0.168.4 | import and resolver compatibility passed |
| SQLAlchemy | 2.1.10 | PyIceberg SQL catalog and dependency checks passed |
| Alembic | 1.20.1 | installed; no LakeGuard migration exists yet |

`pip check` exited 0 with `No broken requirements found` after the complete proposed Python set was installed. No `uv` executable or `uv.lock` exists yet; the recommended lock strategy is a checked-in `pyproject.toml` plus `uv.lock`, generated and verified in Phase 1. This phase did not run a vulnerability audit.

For the frontend candidate, the npm registry reported Next.js 16.5.3 as latest, with Node `>=20.9.0` and React/React DOM peer range `^18.2.0 || ^19.0.0`. Local Node 24.16.0 and React/React DOM 19.3.1 satisfy that metadata. TypeScript 5.9.3 is available. No frontend package install, build, browser test, or service launch was performed. Use an exact npm lockfile during the first approved frontend slice. Next.js 16.5.2 was the official December 2026 security release; the recommendation uses the later 16.5.3 patch on that line.

## Isolated technical experiments

Reproducible experiment source: [`phase0/experiments/phase0_spikes.py`](../../phase0/experiments/phase0_spikes.py). Runtime data and the upstream virtual environment are under ignored `phase0/runtime/` and `phase0/upstream/` paths.

| Experiment / command | Exit | Observed result |
|---|---:|---|
| `python phase0/experiments/phase0_spikes.py iceberg phase0/runtime` | 0 | Real PyIceberg SQLCatalog backed by SQLite. Create table, append v1, full overwrite v2, set properties, scan historical snapshots, and verify candidate hash. See details below. |
| `python phase0/experiments/phase0_spikes.py graph-start phase0/runtime` | 0 | Interrupt persisted for thread `phase0-run-001`; 3 checkpoint rows. |
| `python phase0/experiments/phase0_spikes.py graph-resume phase0/runtime` | 0 | Separate Python process reopened the same SQLite file and resumed decision `phase0-approval-001`; graph completed; integrity `ok`; 4 checkpoint rows. |
| `python phase0/experiments/phase0_spikes.py sqlite phase0/runtime` | 0 | WAL, `synchronous=FULL` and foreign keys on both connections. Second `BEGIN IMMEDIATE` blocked while first writer held a transaction; after release, retry committed and both rows remained. SQLite 3.45.1; measured lock wait 189.4 ms with 150 ms configured busy timeout. |
| `python phase0/experiments/phase0_spikes.py file-lock phase0/runtime` | 0 | Windows `msvcrt` exclusive lock denied a second process while held and allowed it after release. |
| `python phase0/experiments/phase0_spikes.py providers phase0/runtime` | 0 | Ollama adapter imports and `with_structured_output(Diagnosis)` constructs without inference. Pydantic validates allowed fields and rejects an extra `sql` field. Ollama HTTP endpoint unavailable; no provider calls. |

All Python spike commands above used `phase0/upstream/etl-genie-env/Scripts/python.exe` in PowerShell. The exact package and baseline commands, including failed first attempts, are summarized here:

| Command / action | Exit | Result |
|---|---:|---|
| `git ls-remote https://github.com/Nithya656/etl-genie.git HEAD refs/heads/main refs/heads/master` | 0 | Pinned `9759aadb92eda4471264f75687b91ca77d1ad508` |
| `git clone --no-checkout https://github.com/Nithya656/etl-genie.git <workspace>/phase0/upstream/etl-genie` (default sandbox) | 128 | DNS resolution failed |
| Same clone with approved network escalation, then `git checkout --detach 9759aadb92eda4471264f75687b91ca77d1ad508` | 0 | Isolated checkout at the recorded commit |
| `Python311/python.exe main.py` before installing ETL Genie requirements | 1 | `ModuleNotFoundError: langgraph` |
| `Python311/python.exe -m pip install --disable-pip-version-check -r phase0/upstream/etl-genie/requirements.txt` in a new venv | 0 | Installed the unpinned upstream requirements in the isolated venv; exact resolutions are listed above |
| `<etl-genie-env>/Scripts/python.exe main.py` with default Windows console encoding | 1 | `UnicodeEncodeError` on the `→` progress marker |
| `$env:PYTHONIOENCODING='utf-8'; <etl-genie-env>/Scripts/python.exe main.py` | 0 | Completed the 15/4/11 synthetic baseline |
| `<etl-genie-env>/Scripts/python.exe -m pip install 'pyiceberg[pyarrow,sql-sqlite]==0.12.0' 'langgraph-checkpoint-sqlite==3.2.0'` | 0 | Installed pinned Phase 0 lakehouse/checkpoint dependencies |
| `<etl-genie-env>/Scripts/python.exe -m pip install 'fastapi==0.168.4' 'alembic==1.20.1'` | 0 | Installed candidate API/migration dependencies alongside tested stack |
| `<etl-genie-env>/Scripts/python.exe -m pip check` | 0 | `No broken requirements found` |
| `npm view next@latest version; npm view next@16.5.3 version engines peerDependencies --json` | 0 | Registry reports 16.5.3, Node >=20.9.0, React/React DOM 18 or 19 |
| `git init -b main` (default sandbox) | 1 | Sandbox denied `.git` write |
| `git init -b main` with approved local-only escalation | 0 | Local empty repository created; no commit or remote; evaluation environment and runtime files confirmed ignored |

### PyIceberg result

PyIceberg 0.12.0 with `SQLCatalog`/SQLite and a local warehouse successfully created `lakeguard.orders`. V1 snapshot `1613784643291844338` scanned to 2 rows. V2 snapshot `217947580964684725` scanned to 3 rows and carried `lakeguard.operation_id`, `lakeguard.run_id`, and `lakeguard.candidate_hash`.

Full overwrite did **not** create a single snapshot. It created a contiguous pair: `delete` snapshot `5881342698474512091` parented to v1, then `append` snapshot `217947580964684725` parented to that delete snapshot. Both contained the V2 operation properties. The second snapshot was current, and its scanned canonical candidate hash matched the recorded property. V1 and V2 historical scans remained available after later publication.

Overwriting the nonempty table with a zero-row Arrow table created another two-snapshot sequence: `delete` `2256374277503369887` parented to V2, then empty `append` `3908124809865814079`. The current scan then returned 0 rows. This is destructive and must be policy-blocked for an empty candidate in LakeGuard; never let it silently replace a previously nonempty version. The empty write still carries snapshot properties on both snapshots.

The first spike invocation exposed a Windows path issue when the warehouse was passed as a percent-escaped `file://` URI; PyIceberg passed a `/C:/...` path to Arrow. Passing the absolute native Windows path as the warehouse fixed this. The first Arrow write also exposed a required-field/nullability mismatch; matching Arrow field nullability to the Iceberg schema fixed it. The final command passed in the workspace path containing spaces.

### LangGraph, SQLite, and provider boundaries

The LangGraph test used `LANGGRAPH_STRICT_MSGPACK=true`, an interrupt payload containing only proposal ID/revision, durable thread ID equal to the run ID, and a decision identifier on resume. The checkpointer carried state across separate processes. This does not prove LakeGuard's transactional DB-to-checkpoint handoff or stale-approval protection; those remain product tests.

The SQLite contention spike confirms short `BEGIN IMMEDIATE` writes serialize across two connections. The Windows lock spike confirms a local OS lock can enforce a single worker when all worker processes use it. Neither experiment tests worker lease recovery under process termination.

Ollama 0.34.4 is installed, but its local server failed to start with `Access is denied`; `127.0.0.1:11434` was unreachable and no model inventory was obtained. `OPENAI_API_KEY` is present as an environment variable name; its value was never read or printed. The OpenAI LangChain adapter is not installed in the isolated environment. No paid or remote model call was made. Rules-only mode is the only verified operating mode today.

## Verified foundation recommendation

1. Build LakeGuard from the established frameworks in the V3 architecture; do not embed ETL Genie source. Keep a modular Python backend, separate durable worker, local SQLite stores, Next.js UI, and typed ports.
2. Use Python 3.11.9 for the first host-tested lock. Pin Python packages and dependencies with `uv.lock` after maintainer approval. The proposed tested core set is in the compatibility table above; use explicit typed Arrow/Python checks rather than adding Pandera before a concrete need.
3. Use real PyIceberg 0.12.0 with SQLite SQLCatalog and local warehouse. Persist publication intent before writes. Reconcile operation-tagged snapshots as a sequence, reload catalog state, require final-current snapshot and canonical row hash/count verification, and freeze ambiguous outcomes. Block zero-row publication in the product policy.
4. Use LangGraph 1.3.6 with `langgraph-checkpoint-sqlite` 3.2.0 for durable graph continuation. Operational SQLite remains authoritative for decisions. Persist proposal before an interrupt, resume with an acknowledgement ID, re-read approval/hash/base state before mutation, and use strict checkpoint deserialization.
5. Keep default mode rules-only. Add an Ollama adapter only after its local service and model are available for a synthetic smoke test. Add any cloud adapter as opt-in only; no API call or cost is authorized by this Phase 0 work.
6. For frontend metadata, use Node 24.16.0, Next.js 16.5.3, and React 19.3.1; create and test the actual npm lock/build after approval.
7. Complete the deterministic CSV vertical slice, real Iceberg history, durable approval, worker, and integrated UI in sequence. Do not launch parallel feature work until the shared contracts and slice acceptance tests pass.

## Risks and remaining blockers

- Ollama server startup is blocked by local `Access is denied`; no real model provider smoke or FR-005 evidence exists.
- Docker daemon is unavailable. Native local Python experiments passed, but container reproducibility and container-based testing remain unverified.
- No Python 3.12 installation; recommendation uses installed and tested Python 3.11.9. Python 3.14 was discovered but not used for the foundation spike.
- Hardware WMI/CIM inventory is restricted; CPU model and physical-core count are unknown. GPU is verified by `nvidia-smi`.
- The frontend peer metadata is checked, but a Next.js install/build is not tested.
- There is no generated `uv.lock`, LakeGuard code, migrations, API schema, security scan, or full app test suite yet.
- ETL Genie dependencies were not vulnerability-scanned. Its baseline passed only after a Windows UTF-8 console override; source-level path and concurrency concerns make it unsuitable for reuse.

No FR/NFR is marked passed. Foundation ADRs and the implementation plan are proposed and await maintainer approval. Full implementation is paused at this gate.

## Primary references checked

- [ETL Genie upstream](https://github.com/Nithya656/etl-genie)
- [PyIceberg table API](https://py.iceberg.apache.org/reference/pyiceberg/table/)
- [PyIceberg installation and SQL/SQLite extras](https://py.iceberg.apache.org/)
- [LangGraph SQLite checkpoint package](https://github.com/langchain-ai/langgraph/blob/main/libs/checkpoint-sqlite/README.md)
- [Next.js supported versions](https://nextjs.org/support-policy)
- [Next.js December 2026 security release](https://nextjs.org/blog/december-2026-security-release)
- [npm registry metadata for Next.js 16.5.3](https://www.npmjs.com/package/next/v/16.5.3)
- [Node.js release schedule](https://nodejs.org/en/about/previous-releases)
