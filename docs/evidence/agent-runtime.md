# Agent runtime evidence

**Implementation commit:** `fd991e1` (`feat: add typed LangGraph agent runtime`)
**Runtime:** Python 3.11.9; locked LangGraph 1.3.6, `langgraph-checkpoint-sqlite` 3.2.0, LangChain Core 1.9.6 and LangChain Ollama 1.2.0
**Scope:** typed role contracts, deterministic routing, explicit rules fallback, loopback Ollama adapter construction, and SQLite graph checkpoint/interrupt behavior.

## Implemented behavior

- `AgentContext` accepts bounded identifiers and aggregate counts only. It forbids extra keys such as source samples and rejects negative counts. Provider context and output are each limited to 16 KiB.
- Typed outputs are `Diagnosis`, `RemediationProposal`, and `AgentReport`. Repair suggestions are a discriminated allowlist: exact duplicate removal, whitespace normalization, quarantine by rule, and cast by column. The runtime validates evidence IDs, issue IDs, columns, and enabled operation kinds. It only proposes operations; it does not execute them.
- The supervisor's route is deterministic and uses the input profiler's issue IDs. It runs investigator → remediator → reporter when issues exist, and skips remediation when there are none. Inference nodes have no filesystem, SQL, shell, publication, or approval side effects.
- `RulesProvider` is explicitly labeled `rules`; it does not call an LLM. `OllamaStructuredProvider` can be constructed with a loopback URL and Pydantic structured output. The adapter records token usage when the model supplies it.
- Agent workflow checkpoints use `AsyncSqliteSaver` with WAL, `synchronous=FULL`, foreign keys, a 5-second busy timeout, and strict LangGraph msgpack serialization. The approval-wait graph is separate; it is entered only after an external caller persists the proposal. Its interrupt contains proposal ID, revision and hash. Resume carries an acknowledgement ID only, which is not authority to approve or publish.
- Pending approval state carries a graph version and refuses mismatched versions. The caller remains responsible for reading an authoritative operational DB decision and enforcing expiry/staleness before any side effect.

## Commands and results

Commands ran from `.worktrees/agents` using the shared locked backend environment and this worktree's source first on `PYTHONPATH`:

| Command | Exit | Result |
|---|---:|---|
| `$env:PYTHONPATH=(Join-Path (Get-Location) 'backend'); ..\\..\\backend\\.venv\\Scripts\\python.exe -m pytest -q tests` | 0 | **31 passed** in 3.70 seconds: 13 agent/runtime tests plus 18 deterministic-ingestion tests. |
| `..\\..\\backend\\.venv\\Scripts\\ruff.exe check backend\\lakeguard\\agents backend\\lakeguard\\orchestration tests\\test_agent_runtime.py` | 0 | All checks passed. |
| `..\\..\\backend\\.venv\\Scripts\\ruff.exe format --check backend\\lakeguard\\agents backend\\lakeguard\\orchestration tests\\test_agent_runtime.py` | 0 | All 8 owned Python files already formatted. |

The tests verify conditional routing, typed fallback outputs and provenance, operation/evidence reference rejection, context and timeout bounds, actual `with_structured_output(..., include_raw=True)` construction, token usage propagation when available, async SQLite workflow persistence, WAL/FULL/FK pragmas, strict checkpoint integrity, and an interrupt/resume performed by separate Python processes against the same SQLite file. The interrupt payload test asserts that only `proposal_id`, `revision`, and `proposal_hash` are present.

## Failure and repair history

- The first targeted run had three failures: a missing imported operation model was hidden behind the runtime's sanitized `PROVIDER_FAILURE`; the graph version field was not declared in the LangGraph state schema; and an initial context-budget test generated IDs longer than the schema permits. Each root cause was corrected.
- A later checkpoint test exposed that synchronous `SqliteSaver` rejects async graph methods. The async agent workflow now uses `AsyncSqliteSaver`; the separate synchronous approval wait test uses `SqliteSaver`. Both paths run against actual SQLite files.
- Final targeted lint/format checks passed. The final complete branch suite passed all 31 tests.

## Provider verification and limitations

- No inference ran. The Ollama adapter and structured runnable were constructed only; this is not evidence that Ollama or any model is available. Phase 0 recorded that local Ollama startup was denied and its endpoint was unreachable.
- No API/cloud provider adapter is implemented in this scoped change because the cloud adapter package is absent and the shared lockfile is integration-owner-owned. The `StructuredProvider` protocol supports future explicitly configured adapters; there is no automatic switch to a paid provider.
- Real three-role model calls, model outage integration, operational DB proposal persistence, approval expiry/stale checks, job/event records, and replay-to-operation idempotency remain untested and unimplemented here. The eventual UI must use deterministic verified counts/statuses as authority, not agent narrative.
- `aiosqlite==0.22.1` was available in the existing locked environment transitively. The integration owner should declare it directly because this adapter imports it directly, then regenerate the shared lockfile.

## Integrated implementation update

The limitations above record the state of the agent branch when its original test report was written. They are superseded for the integrated workspace by the verified outcomes in `docs/evidence/integration.md`.

- `aiosqlite==0.22.1` is now explicitly declared and locked.
- The provider output schema is constrained using the IDs, evidence references, allowed operation kinds and contract fields available for the current run. Results are checked again against the typed application context.
- Ollama 0.34.4 was started on loopback with cloud disabled. Actual integrated runs using `qwen2.5:0.5b` recorded all three roles successfully for sales v1 and investigator/reporter for clean sales v2.
- A local OpenAI-compatible adapter exists and its request schema and typed response parsing were tested with a local test double. No remote or paid API request was made.
- The persisted graph interrupt resume test uses a separate Python process. The governance integration test also starts a new worker process after approval and verifies Iceberg publication. A worker crash during catalog commit remains a release gap.
