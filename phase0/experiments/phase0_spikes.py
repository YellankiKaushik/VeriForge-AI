"""Reproducible local Phase 0 spikes for LakeGuard AI.

All data and stores are created below the supplied scratch directory. This
script uses only synthetic rows and does not invoke a model or remote API.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import sqlite3
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import TypedDict

import pyarrow as pa
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pyiceberg.catalog import load_catalog
from pyiceberg.schema import Schema
from pyiceberg.types import LongType, NestedField


def emit(payload: dict[str, object]) -> None:
    print(json.dumps(payload, sort_keys=True, default=str))


def canonical_hash(rows: list[dict[str, int]]) -> str:
    ordered = sorted(rows, key=lambda row: row["order_id"])
    data = json.dumps(ordered, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def snapshot_summary(snapshot) -> dict[str, str]:
    return {"operation": snapshot.summary.operation.value, **snapshot.summary.additional_properties}


def run_iceberg(root: Path) -> None:
    root = (root / "iceberg").resolve()
    root.mkdir(parents=True, exist_ok=True)
    warehouse = root / "warehouse"
    warehouse.mkdir(exist_ok=True)
    catalog_db = root / "catalog.db"
    catalog = load_catalog(
        "phase0",
        type="sql",
        uri=f"sqlite:///{catalog_db.as_posix()}",
        warehouse=str(warehouse),
    )
    namespace = "lakeguard"
    try:
        catalog.create_namespace(namespace)
    except Exception as exc:
        if "already exists" not in str(exc).lower():
            raise

    identifier = f"{namespace}.orders"
    schema = Schema(
        NestedField(field_id=1, name="order_id", field_type=LongType(), required=True),
        NestedField(field_id=2, name="amount", field_type=LongType(), required=True),
    )
    arrow_schema = pa.schema(
        [pa.field("order_id", pa.int64(), nullable=False), pa.field("amount", pa.int64(), nullable=False)]
    )
    try:
        catalog.drop_table(identifier)
    except Exception:
        pass
    table = catalog.create_table(identifier=identifier, schema=schema)

    rows_v1 = [{"order_id": 1, "amount": 10}, {"order_id": 2, "amount": 20}]
    rows_v2 = [{"order_id": 1, "amount": 11}, {"order_id": 2, "amount": 20}, {"order_id": 3, "amount": 30}]
    hash_v1 = canonical_hash(rows_v1)
    hash_v2 = canonical_hash(rows_v2)

    table.append(
        pa.Table.from_pylist(rows_v1, schema=arrow_schema),
        snapshot_properties={
            "lakeguard.operation_id": "phase0-op-v1",
            "lakeguard.run_id": "phase0-run-v1",
            "lakeguard.candidate_hash": hash_v1,
        },
    )
    table = catalog.load_table(identifier)
    snapshot_v1 = table.current_snapshot()
    assert snapshot_v1 is not None
    historical_v1 = table.scan(snapshot_id=snapshot_v1.snapshot_id).to_arrow().to_pylist()

    table.overwrite(
        pa.Table.from_pylist(rows_v2, schema=arrow_schema),
        snapshot_properties={
            "lakeguard.operation_id": "phase0-op-v2",
            "lakeguard.run_id": "phase0-run-v2",
            "lakeguard.candidate_hash": hash_v2,
        },
    )
    table = catalog.load_table(identifier)
    snapshot_v2 = table.current_snapshot()
    assert snapshot_v2 is not None
    historical_v2 = table.scan(snapshot_id=snapshot_v2.snapshot_id).to_arrow().to_pylist()
    parent_matches = snapshot_v2.parent_snapshot_id == snapshot_v1.snapshot_id
    operation_matches = [
        snapshot
        for snapshot in table.metadata.snapshots
        if snapshot.summary.get("lakeguard.operation_id") == "phase0-op-v2"
    ]
    actual_hash_v2 = canonical_hash(historical_v2)
    reconciliation = {
        "matching_snapshot_count": len(operation_matches),
        "matching_snapshot_is_current": bool(operation_matches)
        and operation_matches[-1].snapshot_id == snapshot_v2.snapshot_id,
        "matching_snapshots_contiguous_from_expected_base": bool(operation_matches)
        and operation_matches[0].parent_snapshot_id == snapshot_v1.snapshot_id
        and all(
            operation_matches[index].parent_snapshot_id == operation_matches[index - 1].snapshot_id
            for index in range(1, len(operation_matches))
        ),
        "snapshot_candidate_hash": snapshot_v2.summary.get("lakeguard.candidate_hash"),
        "scanned_candidate_hash": actual_hash_v2,
        "candidate_hash_matches": actual_hash_v2 == hash_v2,
    }

    empty = pa.Table.from_pylist([], schema=arrow_schema)
    snapshots_before_empty = len(table.metadata.snapshots)
    table.overwrite(
        empty,
        snapshot_properties={
            "lakeguard.operation_id": "phase0-op-empty",
            "lakeguard.run_id": "phase0-run-empty",
            "lakeguard.candidate_hash": canonical_hash([]),
        },
    )
    table = catalog.load_table(identifier)
    snapshots_after_empty = len(table.metadata.snapshots)
    snapshot_after_empty = table.current_snapshot()
    empty_current_rows = table.scan().to_arrow().to_pylist()
    historical_v1_after_empty = table.scan(snapshot_id=snapshot_v1.snapshot_id).to_arrow().to_pylist()
    historical_v2_after_empty = table.scan(snapshot_id=snapshot_v2.snapshot_id).to_arrow().to_pylist()
    empty_operation_snapshots = [
        snapshot
        for snapshot in table.metadata.snapshots
        if snapshot.summary.get("lakeguard.operation_id") == "phase0-op-empty"
    ]

    assert len(historical_v1) == 2 and canonical_hash(historical_v1) == hash_v1
    assert len(historical_v2) == 3 and actual_hash_v2 == hash_v2
    assert reconciliation["matching_snapshot_count"] >= 1
    assert reconciliation["matching_snapshot_is_current"]
    assert reconciliation["matching_snapshots_contiguous_from_expected_base"]
    assert len(historical_v1_after_empty) == 2
    assert len(historical_v2_after_empty) == 3

    emit(
        {
            "experiment": "pyiceberg",
            "version": importlib.metadata.version("pyiceberg"),
            "catalog": "SQLCatalog/SQLite",
            "table": identifier,
            "snapshot_v1": str(snapshot_v1.snapshot_id),
            "snapshot_v1_rows": len(historical_v1),
            "snapshot_v1_hash": canonical_hash(historical_v1),
            "snapshot_v2": str(snapshot_v2.snapshot_id),
            "snapshot_v2_parent_is_v1": parent_matches,
            "matching_snapshot_sequence": [
                {
                    "snapshot_id": str(snapshot.snapshot_id),
                    "parent_snapshot_id": str(snapshot.parent_snapshot_id),
                    "operation": snapshot.summary.get("operation"),
                    "operation_id": snapshot.summary.get("lakeguard.operation_id"),
                }
                for snapshot in operation_matches
            ],
            "snapshot_v2_rows": len(historical_v2),
            "snapshot_v2_hash": actual_hash_v2,
            "snapshot_v2_properties": snapshot_summary(snapshot_v2),
            "publication_reconciliation": reconciliation,
            "empty_overwrite_snapshot_delta": snapshots_after_empty - snapshots_before_empty,
            "empty_overwrite_current_snapshot_changed": snapshot_after_empty.snapshot_id != snapshot_v2.snapshot_id,
            "empty_overwrite_matching_snapshots": len(empty_operation_snapshots),
            "empty_overwrite_snapshot_sequence": [
                {
                    "snapshot_id": str(snapshot.snapshot_id),
                    "parent_snapshot_id": str(snapshot.parent_snapshot_id),
                    "operation": snapshot.summary.operation.value,
                }
                for snapshot in empty_operation_snapshots
            ],
            "empty_overwrite_rows_remaining": len(empty_current_rows),
            "empty_overwrite_snapshot_summaries": [snapshot_summary(snapshot) for snapshot in empty_operation_snapshots],
            "historical_v1_after_empty_rows": len(historical_v1_after_empty),
            "historical_v2_after_empty_rows": len(historical_v2_after_empty),
            "result": "PASS",
        }
    )


class ApprovalState(TypedDict, total=False):
    proposal_id: str
    decision_id: str
    completed: bool


def build_graph():
    builder = StateGraph(ApprovalState)

    def persist_proposal(state: ApprovalState) -> dict[str, str]:
        return {"proposal_id": state["proposal_id"]}

    def approval_interrupt(state: ApprovalState) -> dict[str, object]:
        decision = interrupt({"proposal_id": state["proposal_id"], "revision": 1})
        return {"decision_id": decision["decision_id"], "completed": True}

    builder.add_node("persist_proposal", persist_proposal)
    builder.add_node("approval_interrupt", approval_interrupt)
    builder.add_edge(START, "persist_proposal")
    builder.add_edge("persist_proposal", "approval_interrupt")
    builder.add_edge("approval_interrupt", END)
    return builder.compile


def graph_process(root: Path, mode: str) -> None:
    os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", "true")
    root = root / "langgraph"
    root.mkdir(parents=True, exist_ok=True)
    db_path = root / "checkpoints.sqlite"
    config = {"configurable": {"thread_id": "phase0-run-001"}}
    from langgraph.checkpoint.sqlite import SqliteSaver

    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=FULL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=5000")
    saver = SqliteSaver(conn)
    saver.setup()
    graph = build_graph()(checkpointer=saver)

    if mode == "graph-start":
        state = graph.invoke({"proposal_id": "phase0-proposal-001"}, config)
        assert state.get("__interrupt__"), state
        checkpoint_count = conn.execute("SELECT count(*) FROM checkpoints").fetchone()[0]
        conn.close()
        emit(
            {
                "experiment": "langgraph-start",
                "version": importlib.metadata.version("langgraph"),
                "checkpoint_sqlite_version": importlib.metadata.version("langgraph-checkpoint-sqlite"),
                "thread_id": config["configurable"]["thread_id"],
                "interrupt_payload": str(state["__interrupt__"][0].value),
                "checkpoint_rows": checkpoint_count,
                "result": "INTERRUPTED_AND_CHECKPOINTED",
            }
        )
        return

    if mode == "graph-resume":
        state = graph.invoke(Command(resume={"decision_id": "phase0-approval-001"}), config)
        assert state.get("completed") is True, state
        assert state.get("decision_id") == "phase0-approval-001", state
        checkpoint_count = conn.execute("SELECT count(*) FROM checkpoints").fetchone()[0]
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        conn.close()
        emit(
            {
                "experiment": "langgraph-resume",
                "version": importlib.metadata.version("langgraph"),
                "thread_id": config["configurable"]["thread_id"],
                "resumed_decision_id": state["decision_id"],
                "completed": state["completed"],
                "checkpoint_rows": checkpoint_count,
                "sqlite_integrity": integrity,
                "result": "PASS",
            }
        )
        return

    raise ValueError(f"Unsupported graph mode: {mode}")


def run_sqlite(root: Path) -> None:
    root = root / "sqlite"
    root.mkdir(parents=True, exist_ok=True)
    db = root / "concurrency.sqlite"
    if db.exists():
        db.unlink()
    first = sqlite3.connect(db, timeout=0.15, isolation_level=None)
    second = sqlite3.connect(db, timeout=0.15, isolation_level=None)
    journal = first.execute("PRAGMA journal_mode=WAL").fetchone()[0]
    first.execute("PRAGMA synchronous=FULL")
    first.execute("PRAGMA foreign_keys=ON")
    first.execute("CREATE TABLE claims(id INTEGER PRIMARY KEY, owner TEXT NOT NULL)")
    second.execute("PRAGMA synchronous=FULL")
    second.execute("PRAGMA foreign_keys=ON")
    second.execute("PRAGMA busy_timeout=150")
    first.execute("BEGIN IMMEDIATE")
    first.execute("INSERT INTO claims(owner) VALUES ('worker-a')")
    started = time.perf_counter()
    blocked_by_lock = False
    try:
        second.execute("BEGIN IMMEDIATE")
    except sqlite3.OperationalError as exc:
        blocked_by_lock = "locked" in str(exc).lower()
    lock_wait_ms = round((time.perf_counter() - started) * 1000, 1)
    first.execute("COMMIT")
    second.execute("BEGIN IMMEDIATE")
    second.execute("INSERT INTO claims(owner) VALUES ('worker-b')")
    second.execute("COMMIT")
    rows = second.execute("SELECT owner FROM claims ORDER BY id").fetchall()
    integrity = second.execute("PRAGMA integrity_check").fetchone()[0]
    synchronous = [
        first.execute("PRAGMA synchronous").fetchone()[0],
        second.execute("PRAGMA synchronous").fetchone()[0],
    ]
    foreign_keys = [
        first.execute("PRAGMA foreign_keys").fetchone()[0],
        second.execute("PRAGMA foreign_keys").fetchone()[0],
    ]
    first.close()
    second.close()
    assert journal.lower() == "wal"
    assert blocked_by_lock
    assert [row[0] for row in rows] == ["worker-a", "worker-b"]
    assert integrity == "ok"
    emit(
        {
            "experiment": "sqlite-concurrency",
            "python_sqlite_version": sqlite3.sqlite_version,
            "journal_mode": journal,
            "synchronous_pragma_values": synchronous,
            "foreign_keys_enabled_per_connection": foreign_keys,
            "first_writer_begin_immediate": "committed",
            "second_writer_blocked_until_release": blocked_by_lock,
            "lock_wait_ms": lock_wait_ms,
            "rows_after_retry": [row[0] for row in rows],
            "integrity": integrity,
            "result": "PASS",
        }
    )


def file_lock_attempt(path: Path) -> dict[str, object]:
    if os.name != "nt":
        raise RuntimeError("This Phase 0 OS lock spike currently targets Windows")
    import msvcrt

    with path.open("r+b") as handle:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            return {"acquired": False, "error_type": type(exc).__name__}
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        return {"acquired": True}


def run_file_lock(root: Path) -> None:
    if os.name != "nt":
        raise RuntimeError("This Phase 0 OS lock spike currently targets Windows")
    import msvcrt

    root = root / "worker-lock"
    root.mkdir(parents=True, exist_ok=True)
    path = root / "worker.lock"
    with path.open("w+b") as handle:
        handle.write(b"\0")
        handle.flush()
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        blocked = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "file-lock-attempt", str(path)],
            check=True,
            capture_output=True,
            text=True,
        )
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    released = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "file-lock-attempt", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    blocked_result = json.loads(blocked.stdout)
    released_result = json.loads(released.stdout)
    assert blocked_result["acquired"] is False
    assert released_result["acquired"] is True
    emit(
        {
            "experiment": "windows-worker-lock",
            "os": os.name,
            "second_process_blocked_while_held": not blocked_result["acquired"],
            "second_process_acquired_after_release": released_result["acquired"],
            "result": "PASS",
        }
    )


def run_providers() -> None:
    from pydantic import BaseModel, ConfigDict, Field
    from langchain_ollama import ChatOllama

    class Diagnosis(BaseModel):
        model_config = ConfigDict(extra="forbid")
        issue_ids: list[str]
        confidence: float = Field(ge=0, le=1)

    adapter = ChatOllama(model="llama3.1", temperature=0)
    structured_supported = callable(getattr(adapter, "with_structured_output", None))
    structured_runnable_constructed = False
    structured_error = None
    if structured_supported:
        try:
            adapter.with_structured_output(Diagnosis)
            structured_runnable_constructed = True
        except Exception as exc:
            structured_error = type(exc).__name__

    validated = Diagnosis.model_validate_json('{"issue_ids":["DQ-001"],"confidence":0.7}')
    extra_field_rejected = False
    try:
        Diagnosis.model_validate_json('{"issue_ids":[],"confidence":0.1,"sql":"DROP TABLE x"}')
    except Exception:
        extra_field_rejected = True

    ollama_reachable = False
    ollama_error = None
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=1.5) as response:
            ollama_reachable = response.status == 200
    except Exception as exc:
        ollama_error = type(exc).__name__

    def version(name: str) -> str | None:
        try:
            return importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            return None

    emit(
        {
            "experiment": "providers-and-structured-output",
            "versions": {
                name: version(name)
                for name in ("langchain", "langchain-core", "langchain-ollama", "langchain-openai", "openai")
            },
            "ollama_adapter_imported": True,
            "ollama_local_endpoint_reachable": ollama_reachable,
            "ollama_endpoint_error_type": ollama_error,
            "openai_key_present": bool(os.environ.get("OPENAI_API_KEY")),
            "openai_adapter_installed": version("langchain-openai") is not None,
            "provider_calls_made": 0,
            "structured_output_method_available": structured_supported,
            "structured_runnable_constructed_without_inference": structured_runnable_constructed,
            "structured_runnable_error_type": structured_error,
            "synthetic_schema_validation": validated.model_dump(),
            "extra_field_rejected": extra_field_rejected,
            "result": "PASS" if structured_runnable_constructed and extra_field_rejected else "PARTIAL",
        }
    )


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit(
            "usage: phase0_spikes.py iceberg|graph-start|graph-resume|sqlite|file-lock|file-lock-attempt|providers [scratch-dir]"
        )
    mode = sys.argv[1]
    root = Path(sys.argv[2] if len(sys.argv) > 2 else "phase0/runtime").resolve()
    if mode == "iceberg":
        run_iceberg(root)
    elif mode in {"graph-start", "graph-resume"}:
        graph_process(root, mode)
    elif mode == "sqlite":
        run_sqlite(root)
    elif mode == "file-lock":
        run_file_lock(root)
    elif mode == "file-lock-attempt":
        if len(sys.argv) != 3:
            raise SystemExit("file-lock-attempt requires a lock path")
        emit(file_lock_attempt(Path(sys.argv[2])))
    elif mode == "providers":
        run_providers()
    else:
        raise SystemExit(f"unknown mode: {mode}")


if __name__ == "__main__":
    main()
