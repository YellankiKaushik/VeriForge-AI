from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import socket
import sqlite3
import threading
import time
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path, PurePosixPath
from typing import Any, Protocol

from langgraph.types import Command
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session, sessionmaker

from veriforge.agents.providers import (
    LocalApiStructuredProvider,
    OllamaStructuredProvider,
    RulesProvider,
)
from veriforge.agents.runtime import AgentCallError, AgentRuntime
from veriforge.agents.schemas import AgentContext
from veriforge.api.security import timestamp, utc_now
from veriforge.config import Settings
from veriforge.domain.contracts import DatasetContract
from veriforge.ingestion.parser import IngestionError, parse_source
from veriforge.ingestion.storage import write_artifact
from veriforge.jobs.intake import FolderBinding, FolderIntakeService
from veriforge.jobs.locking import WorkerLock
from veriforge.jobs.scheduler import ScheduleService
from veriforge.lakehouse.catalog import LocalSqlCatalogConfig, catalog_name_for_root
from veriforge.lakehouse.gold import publish_sales_gold
from veriforge.lakehouse.intents import SqlitePublicationIntentRepository
from veriforge.lakehouse.publisher import (
    IcebergPublisher,
    StaleBaseSnapshotError,
    canonical_candidate_hash,
    iceberg_schema_from_contract,
    schema_fingerprint,
)
from veriforge.orchestration.checkpoint import AsyncSqliteGraphCheckpoint
from veriforge.orchestration.graph import (
    GRAPH_VERSION,
    build_agent_workflow,
    build_approval_wait_graph,
)
from veriforge.persistence.models import (
    Approval,
    AuditEvent,
    Contract,
    Job,
    Proposal,
    Publication,
    ResumeIntent,
    Run,
    RunEvent,
    Upload,
)
from veriforge.quality.arrow import candidate_table
from veriforge.quality.engine import QualityError, run_quality_pipeline
from veriforge.quality.export import candidate_csv_bytes, quarantine_csv_bytes
from veriforge.quality.verification import verify_candidate

LOGGER = logging.getLogger("veriforge.worker")


@dataclass(frozen=True)
class ClaimedJob:
    id: str
    run_id: str
    kind: str


@dataclass(frozen=True)
class PublishResult:
    snapshot_id: str
    snapshot_sequence: tuple[str, ...]
    row_count: int
    candidate_hash: str


class PublisherPort(Protocol):
    def current_snapshot_id(self, dataset_id: str, *, layer: str = "silver") -> str | None: ...

    def reconcile(self, operation_id: str) -> PublishResult: ...

    def publish(
        self,
        *,
        dataset_id: str,
        run_id: str,
        contract: DatasetContract,
        candidate: Any,
        candidate_hash: str,
        expected_base_snapshot_id: str | None,
    ) -> PublishResult: ...


def _hash_json(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _event(db: Session, run_id: str, event_type: str, payload: dict[str, Any]) -> None:
    last_seq = db.scalar(
        select(RunEvent.seq).where(RunEvent.run_id == run_id).order_by(RunEvent.seq.desc()).limit(1)
    )
    db.add(
        RunEvent(
            id=str(uuid.uuid4()),
            run_id=run_id,
            seq=(last_seq or 0) + 1,
            event_type=event_type,
            payload_json=json.dumps(payload, ensure_ascii=False, sort_keys=True),
            occurred_at=timestamp(),
        )
    )
    db.flush()


def _audit(
    db: Session,
    *,
    actor: str,
    action: str,
    resource_type: str,
    resource_id: str,
    correlation_id: str,
    payload: dict[str, Any],
    result: str = "ACCEPTED",
) -> None:
    db.add(
        AuditEvent(
            id=str(uuid.uuid4()),
            actor_id=actor,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            correlation_id=correlation_id,
            result=result,
            payload_json=json.dumps(payload, ensure_ascii=False, sort_keys=True),
            occurred_at=timestamp(),
        )
    )


def _safe_source_path(root: Path, relative_value: str) -> Path:
    relative = PurePosixPath(relative_value)
    if relative.is_absolute() or ".." in relative.parts:
        raise IngestionError("UNSAFE_STORAGE_PATH", "raw source path is invalid")
    resolved_root = root.resolve()
    candidate = resolved_root.joinpath(*relative.parts)
    candidate_part = resolved_root
    for part in relative.parts:
        candidate_part = candidate_part / part
        if candidate_part.is_symlink():
            raise IngestionError("UNSAFE_STORAGE_PATH", "raw source path cannot traverse symlinks")
    resolved = candidate.resolve(strict=True)
    if not resolved.is_relative_to(resolved_root) or not resolved.is_file():
        raise IngestionError("UNSAFE_STORAGE_PATH", "raw source path is outside storage root")
    return resolved


class VeriForgeWorker:
    def __init__(
        self,
        settings: Settings,
        session_factory: sessionmaker[Session],
        worker_id: str | None = None,
        publisher: PublisherPort | None = None,
        slots: int = 2,
    ) -> None:
        self.settings = settings
        self.session_factory = session_factory
        self.worker_id = worker_id or f"{socket.gethostname()}-{os.getpid()}"
        self.publisher = publisher
        self.slots = slots
        self._stop = threading.Event()
        self._publisher_lock = threading.Lock()
        self._active: set[str] = set()
        self._lock = WorkerLock(settings.data_root / "locks" / "worker.lock")
        self._heartbeat_path = settings.data_root / "runtime" / "worker-heartbeat.json"
        self._stop_path = settings.data_root / "runtime" / "worker-stop.request"
        self._schedules = ScheduleService(session_factory)
        self._intake = FolderIntakeService(
            session_factory,
            settings.data_root,
            tuple(FolderBinding(dataset_id, path) for dataset_id, path in settings.watched_folders),
            max_bytes=settings.max_upload_bytes,
        )

    def request_stop(self) -> None:
        self._stop.set()

    def _publish_gold(
        self, run_id: str, dataset_id: str, snapshot_id: str, candidate_hash: str
    ) -> None:
        if not isinstance(self.publisher, IcebergPublisher):
            return
        with self.session_factory() as db:
            run = db.get(Run, run_id)
            contract = db.get(Contract, run.contract_id) if run is not None else None
            if contract is None:
                raise RuntimeError("source contract is unavailable for Gold publication")
            source_contract = DatasetContract.model_validate_json(contract.body_json)
        with self._publisher_lock:
            publish_sales_gold(
                self.publisher,
                dataset_id=dataset_id,
                run_id=run_id,
                source_contract=source_contract,
                silver_snapshot_id=snapshot_id,
                silver_candidate_hash=candidate_hash,
            )

    def _write_heartbeat(self, status: str) -> None:
        payload = json.dumps(
            {
                "worker_id": self.worker_id,
                "pid": os.getpid(),
                "status": status,
                "active_jobs": len(self._active),
                "heartbeat_at": timestamp(),
            },
            separators=(",", ":"),
        ).encode("utf-8")
        write_artifact(self.settings.data_root, Path("runtime/worker-heartbeat.json"), payload)

    def _recover_after_lock(self) -> None:
        publications_to_reconcile: list[tuple[str, str, str]] = []
        with self.session_factory() as db:
            stuck_jobs = list(db.scalars(select(Job).where(Job.state == "RUNNING")))
            stuck_jobs.extend(
                db.scalars(
                    select(Job)
                    .join(Run, Run.id == Job.run_id)
                    .where(
                        Job.state == "FAILED",
                        Run.status == "RECOVERY_REQUIRED",
                        Run.error_code == "GOLD_PUBLICATION_RECOVERY_REQUIRED",
                    )
                )
            )
            for job in stuck_jobs:
                run = db.get(Run, job.run_id)
                if run is None:
                    job.state = "FAILED"
                    job.last_error_code = "RUN_MISSING"
                    continue
                if run.status in {"PUBLISHING", "RECOVERY_REQUIRED"}:
                    publication = db.scalar(select(Publication).where(Publication.run_id == run.id))
                    if run.status == "PUBLISHING" and (
                        publication is None
                        or (publication.state == "INTENT" and publication.write_started_at is None)
                    ):
                        # No external write was admitted. Reprocessing keeps the same
                        # run and candidate identity and rechecks any approval binding.
                        run.status = "QUEUED"
                        run.error_code = None
                        run.state_version += 1
                        run.updated_at = timestamp()
                        job.state = "QUEUED"
                        job.last_error_code = None
                        if job.kind == "APPROVAL_RESUME":
                            intent = db.scalar(
                                select(ResumeIntent).where(
                                    ResumeIntent.run_id == run.id,
                                    ResumeIntent.state == "CLAIMED",
                                )
                            )
                            if intent is not None:
                                intent.state = "PENDING"
                        _event(db, run.id, "RUN_REQUEUED_AFTER_RESTART", {"status": "QUEUED"})
                        _audit(
                            db,
                            actor="worker",
                            action="PUBLICATION_REQUEUED",
                            resource_type="run",
                            resource_id=run.id,
                            correlation_id=run.id,
                            payload={"write_started": False},
                        )
                        job.lease_owner = job.lease_until = job.heartbeat_at = None
                        continue
                    if run.status != "RECOVERY_REQUIRED":
                        run.status = "RECOVERY_REQUIRED"
                        run.error_code = "WORKER_RESTART_DURING_PUBLICATION"
                        _event(db, run.id, "RECOVERY_REQUIRED", {"error_code": run.error_code})
                    job.state = "FAILED"
                    job.last_error_code = run.error_code
                    if publication is not None:
                        publications_to_reconcile.append((run.id, job.id, publication.operation_id))
                else:
                    run.status = "QUEUED"
                    run.state_version += 1
                    run.updated_at = timestamp()
                    job.state = "QUEUED"
                    if job.kind == "APPROVAL_RESUME":
                        intent = db.scalar(
                            select(ResumeIntent).where(
                                ResumeIntent.run_id == run.id, ResumeIntent.state == "CLAIMED"
                            )
                        )
                        if intent is not None:
                            intent.state = "PENDING"
                    _event(db, run.id, "RUN_REQUEUED_AFTER_RESTART", {"status": "QUEUED"})
                job.lease_owner = None
                job.lease_until = None
                job.heartbeat_at = None
            db.commit()
        if self.publisher is None:
            return
        for run_id, job_id, operation_id in publications_to_reconcile:
            try:
                result = self.publisher.reconcile(operation_id)
            except Exception as exc:
                LOGGER.warning(
                    json.dumps(
                        {
                            "event": "publication_reconciliation_failed",
                            "run_id": run_id,
                            "operation_id": operation_id,
                            "error_type": type(exc).__name__,
                        }
                    )
                )
                continue
            with self.session_factory() as db:
                run = db.get(Run, run_id)
                if run is None or run.candidate_hash != result.candidate_hash:
                    continue
                dataset_id = run.dataset_id
                counts = json.loads(run.counts_json or "{}")
                if counts.get("candidate_rows") != result.row_count:
                    continue
            try:
                self._publish_gold(run_id, dataset_id, result.snapshot_id, result.candidate_hash)
            except Exception as exc:
                LOGGER.warning(
                    json.dumps(
                        {
                            "event": "gold_reconciliation_failed",
                            "run_id": run_id,
                            "operation_id": operation_id,
                            "error_type": type(exc).__name__,
                        }
                    )
                )
                continue
            with self.session_factory() as db:
                run = db.get(Run, run_id)
                job = db.get(Job, job_id)
                if run is None or job is None or run.candidate_hash != result.candidate_hash:
                    continue
                counts = json.loads(run.counts_json or "{}")
                if counts.get("candidate_rows") != result.row_count:
                    continue
                counts["published_rows"] = result.row_count
                run.counts_json = json.dumps(counts, sort_keys=True)
                run.status = "SUCCEEDED"
                run.error_code = None
                run.state_version += 1
                run.updated_at = run.finished_at = timestamp()
                job.state = "DONE"
                job.last_error_code = None
                intent = db.scalar(
                    select(ResumeIntent).where(
                        ResumeIntent.run_id == run_id, ResumeIntent.state == "CLAIMED"
                    )
                )
                if intent is not None:
                    intent.state = "DONE"
                _event(db, run_id, "PUBLICATION_RECOVERED", {"snapshot_id": result.snapshot_id})
                _audit(
                    db,
                    actor="worker",
                    action="PUBLICATION_RECOVERED",
                    resource_type="run",
                    resource_id=run_id,
                    correlation_id=run_id,
                    payload={"snapshot_id": result.snapshot_id, "operation_id": operation_id},
                )
                db.commit()

    def _claim_job(self) -> ClaimedJob | None:
        with self.session_factory() as db:
            db.execute(text("BEGIN IMMEDIATE"))
            now = timestamp()
            job = db.scalar(
                select(Job)
                .where(Job.state.in_(["QUEUED", "RETRY_WAIT"]), Job.available_at <= now)
                .order_by(Job.available_at, Job.id)
                .limit(1)
            )
            if job is None:
                db.commit()
                return None
            claimed_at = utc_now()
            job.state = "RUNNING"
            job.attempts += 1
            job.lease_owner = self.worker_id
            job.lease_until = timestamp(claimed_at + timedelta(seconds=60))
            job.heartbeat_at = timestamp(claimed_at)
            run = db.get(Run, job.run_id)
            if run is None or run.status not in {"QUEUED", "WAITING_APPROVAL", "RETRY_WAIT"}:
                job.state = "FAILED"
                job.last_error_code = "RUN_STATE_CONFLICT"
                db.commit()
                return None
            previous_state = run.status
            run.status = "RUNNING"
            run.state_version += 1
            run.updated_at = timestamp(claimed_at)
            if job.kind == "APPROVAL_RESUME":
                resume_intent = db.scalar(
                    select(ResumeIntent)
                    .where(ResumeIntent.run_id == run.id, ResumeIntent.state == "PENDING")
                    .order_by(ResumeIntent.created_at.desc())
                    .limit(1)
                )
                if resume_intent is None:
                    job.state = "FAILED"
                    job.last_error_code = "RESUME_INTENT_MISSING"
                    run.status = "RECOVERY_REQUIRED"
                    run.error_code = "RESUME_INTENT_MISSING"
                    run.state_version += 1
                    db.commit()
                    return None
                resume_intent.state = "CLAIMED"
            _event(db, run.id, "RUN_STARTED", {"previous_status": previous_state})
            db.commit()
            return ClaimedJob(id=job.id, run_id=job.run_id, kind=job.kind)

    def _heartbeat_leases(self) -> None:
        heartbeat = timestamp()
        lease_until = timestamp(utc_now() + timedelta(seconds=60))
        with self.session_factory() as db:
            db.execute(
                update(Job)
                .where(Job.state == "RUNNING", Job.lease_owner == self.worker_id)
                .values(heartbeat_at=heartbeat, lease_until=lease_until)
            )
            db.commit()

    def _load_run_material(
        self, db: Session, run_id: str
    ) -> tuple[Run, Upload, DatasetContract, Contract, bytes]:
        run = db.get(Run, run_id)
        if run is None:
            raise IngestionError("RUN_NOT_FOUND", "run record is missing")
        upload = db.get(Upload, run.upload_id)
        contract_record = db.get(Contract, run.contract_id)
        if upload is None or contract_record is None:
            raise IngestionError("RUN_INPUT_MISSING", "run input or contract is missing")
        raw_path = _safe_source_path(self.settings.data_root, upload.raw_path)
        raw = raw_path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != upload.sha256:
            raise IngestionError("RAW_HASH_MISMATCH", "raw source integrity check failed")
        contract = DatasetContract.model_validate_json(contract_record.body_json)
        return run, upload, contract, contract_record, raw

    def _agent_context(self, run_id: str, contract: DatasetContract, report: Any) -> AgentContext:
        issue_ids = [violation.rule_id for violation in report.violations]
        if report.exact_duplicate_rows:
            issue_ids.append("exact_duplicates")
        issue_ids = list(dict.fromkeys(issue_ids))
        all_issue_count = len(issue_ids)
        if len(issue_ids) > 32:
            issue_ids = issue_ids[:31] + (
                ["exact_duplicates"] if report.exact_duplicate_rows else issue_ids[31:32]
            )
        evidence_refs = ["profile:deterministic-counts"]
        evidence_refs.extend(
            f"rule:{rule_id}"
            for rule_id in issue_ids
            if rule_id != "exact_duplicates" and len(f"rule:{rule_id}") <= 96
        )
        if report.exact_duplicate_rows:
            evidence_refs.append("profile:exact-duplicates")
        return AgentContext(
            run_id=uuid.UUID(run_id),
            issue_ids=issue_ids,
            evidence_refs=evidence_refs,
            contract_fields=[field.name for field in contract.fields[:32]],
            allowed_operations=list(
                dict.fromkeys([*contract.auto_operations, "quarantine_by_rule"])
            ),
            aggregate_counts={
                "raw_rows": report.raw_rows,
                "duplicate_rows": report.exact_duplicate_rows,
                "unique_rows": report.unique_rows,
                "candidate_rows": report.candidate_rows,
                "pending_review_rows": report.pending_review_rows,
                "missing_cells": report.missing_cells_after_dedupe,
            },
            decision_status="PENDING" if report.pending_review_rows else "NOT_REQUIRED",
            limitations=[
                "Agent input contains aggregates and rule identifiers only.",
                *(
                    ["Some issue identifiers or contract fields were omitted from model context."]
                    if all_issue_count > 32 or len(contract.fields) > 32
                    else []
                ),
            ],
        )

    async def _invoke_agent_graph(
        self,
        *,
        thread_id: str,
        context: AgentContext,
        provider: Any,
    ) -> dict[str, Any]:
        runtime = AgentRuntime(
            provider,
            timeout_seconds=self.settings.agent_timeout_seconds,
            max_attempts=2,
        )
        async with AsyncSqliteGraphCheckpoint(self.settings.agent_checkpoint_path) as checkpoint:
            if checkpoint.saver is None:
                raise RuntimeError("agent checkpoint saver did not initialize")
            graph = build_agent_workflow(runtime, checkpointer=checkpoint.saver)
            config = {"configurable": {"thread_id": thread_id}}
            existing = await graph.aget_state(config)
            if existing.values.get("graph_version") == GRAPH_VERSION and not existing.next:
                return dict(existing.values)
            return await graph.ainvoke({"run_id": str(context.run_id), "context": context}, config)

    def _execute_agent_workflow(
        self, run_id: str, contract: DatasetContract, report: Any
    ) -> dict[str, Any]:
        context = self._agent_context(run_id, contract, report)
        provider: Any = RulesProvider()
        if self.settings.agent_provider == "ollama" and self.settings.ollama_model:
            try:
                provider = OllamaStructuredProvider.from_config(
                    model_name=self.settings.ollama_model,
                    base_url=self.settings.ollama_base_url,
                    request_timeout_seconds=self.settings.agent_timeout_seconds,
                )
            except ValueError:
                provider = RulesProvider()
        elif self.settings.agent_provider == "ollama":
            provider = RulesProvider()
        elif self.settings.agent_provider == "local-api" and self.settings.local_api_model:
            try:
                provider = LocalApiStructuredProvider(
                    base_url=self.settings.local_api_url, model_name=self.settings.local_api_model
                )
            except ValueError:
                provider = RulesProvider()

        failures: list[dict[str, Any]] = []
        try:
            state = asyncio.run(
                self._invoke_agent_graph(
                    thread_id=f"agent:{run_id}", context=context, provider=provider
                )
            )
        except AgentCallError as exc:
            if exc.provenance is not None:
                failures.append(exc.provenance.model_dump(mode="json"))
            state = asyncio.run(
                self._invoke_agent_graph(
                    thread_id=f"agent:{run_id}:rules-fallback",
                    context=context,
                    provider=RulesProvider(),
                )
            )
        except Exception as exc:
            LOGGER.exception(
                json.dumps(
                    {
                        "event": "agent_workflow_fallback",
                        "run_id": run_id,
                        "error_type": type(exc).__name__,
                    }
                )
            )
            state = asyncio.run(
                self._invoke_agent_graph(
                    thread_id=f"agent:{run_id}:rules-fallback",
                    context=context,
                    provider=RulesProvider(),
                )
            )
        return {
            "graph_version": state.get("graph_version", GRAPH_VERSION),
            "mode": state.get("mode", "rules"),
            "agent_records": [
                *failures,
                *[record.model_dump(mode="json") for record in state.get("agent_records", [])],
            ],
            "diagnosis": (
                state["diagnosis"].model_dump(mode="json") if state.get("diagnosis") else None
            ),
            "proposal": state["proposal"].model_dump(mode="json")
            if state.get("proposal")
            else None,
            "report": state["report"].model_dump(mode="json") if state.get("report") else None,
        }

    async def _start_approval_checkpoint(
        self, run_id: str, proposal_id: str, revision: int, proposal_hash: str
    ) -> None:
        async with AsyncSqliteGraphCheckpoint(self.settings.agent_checkpoint_path) as checkpoint:
            if checkpoint.saver is None:
                raise RuntimeError("approval checkpoint saver did not initialize")
            graph = build_approval_wait_graph(checkpointer=checkpoint.saver)
            config = {"configurable": {"thread_id": f"approval:{run_id}:{revision}"}}
            state = await graph.ainvoke(
                {
                    "run_id": run_id,
                    "graph_version": GRAPH_VERSION,
                    "proposal_id": proposal_id,
                    "revision": revision,
                    "proposal_hash": proposal_hash,
                },
                config,
            )
            if not state.get("__interrupt__"):
                raise RuntimeError("approval graph did not persist its interrupt")

    async def _resume_approval_checkpoint(
        self, run_id: str, proposal_id: str, revision: int, proposal_hash: str, approval_id: str
    ) -> None:
        async with AsyncSqliteGraphCheckpoint(self.settings.agent_checkpoint_path) as checkpoint:
            if checkpoint.saver is None:
                raise RuntimeError("approval checkpoint saver did not initialize")
            graph = build_approval_wait_graph(checkpointer=checkpoint.saver)
            config = {"configurable": {"thread_id": f"approval:{run_id}:{revision}"}}
            current = await graph.aget_state(config)
            if not current.values:
                started = await graph.ainvoke(
                    {
                        "run_id": run_id,
                        "graph_version": GRAPH_VERSION,
                        "proposal_id": proposal_id,
                        "revision": revision,
                        "proposal_hash": proposal_hash,
                    },
                    config,
                )
                if not started.get("__interrupt__"):
                    raise RuntimeError("approval graph failed to pause before resume")
                current = await graph.aget_state(config)
            if not current.next:
                if current.values.get("acknowledgement_id") == approval_id:
                    return
                raise RuntimeError("approval checkpoint is complete for a different decision")
            resumed = await graph.ainvoke(
                Command(resume={"acknowledgement_id": approval_id}), config
            )
            if resumed.get("acknowledgement_id") != approval_id:
                raise RuntimeError("approval graph resume acknowledgement differs")

    def _mark_checkpoint_recovery(self, run_id: str, error_code: str) -> None:
        with self.session_factory() as db:
            run = db.get(Run, run_id)
            if run is None:
                return
            run.status = "RECOVERY_REQUIRED"
            run.state_version += 1
            run.updated_at = timestamp()
            run.error_code = error_code
            _event(db, run.id, "RECOVERY_REQUIRED", {"error_code": error_code})
            _audit(
                db,
                actor="worker",
                action="CHECKPOINT_RECOVERY_REQUIRED",
                resource_type="run",
                resource_id=run.id,
                correlation_id=run.id,
                payload={"error_code": error_code},
                result="FAILED",
            )
            db.commit()

    def _record_agent_execution(self, run_id: str, agent_workflow: dict[str, Any]) -> None:
        with self.session_factory() as db:
            run = db.get(Run, run_id)
            if run is None:
                return
            run.mode = agent_workflow.get("mode", "rules")
            roles = [record.get("role") for record in agent_workflow.get("agent_records", [])]
            _event(
                db,
                run.id,
                "AGENT_WORKFLOW_COMPLETED",
                {
                    "mode": run.mode,
                    "graph_version": agent_workflow.get("graph_version", GRAPH_VERSION),
                    "roles": roles,
                },
            )
            _audit(
                db,
                actor="worker",
                action="AGENT_WORKFLOW_COMPLETED",
                resource_type="run",
                resource_id=run.id,
                correlation_id=run.id,
                payload={"mode": run.mode, "roles": roles},
            )
            db.commit()

    def _save_candidate(
        self,
        run_id: str,
        contract: DatasetContract,
        report: Any,
        candidate: tuple[dict[str, Any], ...],
        quality_candidate_hash: str,
    ) -> dict[str, Any]:
        candidate_bytes = candidate_csv_bytes(contract, candidate)
        relative = Path("artifacts") / "runs" / run_id / "candidate.csv"
        candidate_path = write_artifact(self.settings.data_root, relative, candidate_bytes)
        return {
            "run_id": run_id,
            "candidate_path": candidate_path,
            "candidate_bytes": len(candidate_bytes),
            "candidate_file_sha256": hashlib.sha256(candidate_bytes).hexdigest(),
            "candidate_hash": report.candidate_hash,
            "quality_candidate_hash": quality_candidate_hash,
            "schema_version": contract.version,
        }

    def _record_waiting_approval(
        self,
        job: ClaimedJob,
        *,
        report: Any,
        manifest: dict[str, Any],
        contract_record: Contract,
        expected_base_snapshot_id: str | None,
    ) -> tuple[str, int, str] | None:
        now = utc_now()
        dispositions = report.dispositions
        pending_ordinals = [
            item.ordinal for item in dispositions if item.disposition == "PENDING_REVIEW"
        ]
        operations_by_rule: dict[str, list[int]] = {}
        assigned_ordinals: set[int] = set()
        for violation in sorted(report.violations, key=lambda item: (item.ordinal, item.rule_id)):
            if violation.ordinal in assigned_ordinals:
                continue
            operations_by_rule.setdefault(violation.rule_id, []).append(violation.ordinal)
            assigned_ordinals.add(violation.ordinal)
        operations = [
            {
                "type": "quarantine_by_rule",
                "rule_id": rule_id,
                "row_ordinals": sorted(set(ordinals)),
            }
            for rule_id, ordinals in sorted(operations_by_rule.items())
        ]
        simulation = {
            "raw_rows": report.raw_rows,
            "duplicate_rows": report.exact_duplicate_rows,
            "pending_review_rows": len(pending_ordinals),
            "candidate_rows": report.candidate_rows,
            "pending_ordinals": pending_ordinals,
            "candidate_hash": report.candidate_hash,
            "expected_base_snapshot_id": expected_base_snapshot_id,
        }
        proposal_hash = _hash_json(
            {
                "run_id": job.run_id,
                "revision": 1,
                "input_hash": report.input_sha256,
                "candidate_hash": report.candidate_hash,
                "contract_hash": contract_record.contract_hash,
                "operations": operations,
                "simulation": simulation,
            }
        )
        with self.session_factory() as db:
            db.execute(text("BEGIN IMMEDIATE"))
            run = db.get(Run, job.run_id)
            current_job = db.get(Job, job.id)
            if run is None or current_job is None or run.status != "RUNNING":
                db.rollback()
                return
            record = Proposal(
                id=str(uuid.uuid4()),
                run_id=run.id,
                revision=1,
                operations_json=json.dumps(operations, ensure_ascii=False, sort_keys=True),
                input_hash=report.input_sha256,
                candidate_hash=report.candidate_hash,
                contract_hash=contract_record.contract_hash,
                proposal_hash=proposal_hash,
                simulation_json=json.dumps(simulation, ensure_ascii=False, sort_keys=True),
                status="PENDING",
                expires_at=timestamp(now + timedelta(hours=24)),
                created_at=timestamp(now),
            )
            run.status = "WAITING_APPROVAL"
            run.state_version += 1
            run.updated_at = timestamp(now)
            run.counts_json = json.dumps(
                {
                    "raw_rows": report.raw_rows,
                    "duplicate_rows": report.exact_duplicate_rows,
                    "unique_rows": report.unique_rows,
                    "candidate_rows": report.candidate_rows,
                    "pending_review_rows": report.pending_review_rows,
                },
                sort_keys=True,
            )
            run.candidate_hash = report.candidate_hash
            run.mode = manifest.get("agent_workflow", {}).get("mode", "rules")
            run.report_json = json.dumps(
                {"report": report.model_dump(mode="json"), "manifest": manifest},
                ensure_ascii=False,
                sort_keys=True,
            )
            current_job.state = "DONE"
            current_job.lease_owner = None
            current_job.lease_until = None
            current_job.heartbeat_at = None
            db.add(record)
            _event(
                db,
                run.id,
                "PROPOSAL_CREATED",
                {"proposal_id": record.id, "revision": 1, "proposal_hash": proposal_hash},
            )
            _event(
                db,
                run.id,
                "RUN_WAITING_APPROVAL",
                {"status": "WAITING_APPROVAL", "pending_review_rows": report.pending_review_rows},
            )
            _audit(
                db,
                actor="worker",
                action="PROPOSAL_CREATED",
                resource_type="proposal",
                resource_id=record.id,
                correlation_id=run.id,
                payload={
                    "run_id": run.id,
                    "revision": 1,
                    "pending_review_rows": report.pending_review_rows,
                },
            )
            db.commit()
            checkpoint_values = (record.id, record.revision, record.proposal_hash)
        try:
            asyncio.run(
                self._start_approval_checkpoint(
                    run.id,
                    checkpoint_values[0],
                    checkpoint_values[1],
                    checkpoint_values[2],
                )
            )
        except Exception as exc:
            LOGGER.exception(
                json.dumps(
                    {
                        "event": "approval_checkpoint_unavailable",
                        "run_id": job.run_id,
                        "error_type": type(exc).__name__,
                    }
                )
            )
            self._mark_checkpoint_recovery(job.run_id, "APPROVAL_CHECKPOINT_UNAVAILABLE")
        return checkpoint_values

    def _mark_without_publisher(self, job: ClaimedJob) -> None:
        with self.session_factory() as db:
            run = db.get(Run, job.run_id)
            current_job = db.get(Job, job.id)
            if run is None or current_job is None:
                return
            run.status = "FAILED"
            run.state_version += 1
            run.updated_at = timestamp()
            run.finished_at = run.updated_at
            run.error_code = "PUBLISHER_UNAVAILABLE"
            current_job.state = "FAILED"
            current_job.last_error_code = run.error_code
            current_job.lease_owner = None
            current_job.lease_until = None
            if job.kind == "APPROVAL_RESUME":
                resume_intent = db.scalar(
                    select(ResumeIntent).where(
                        ResumeIntent.run_id == run.id, ResumeIntent.state == "CLAIMED"
                    )
                )
                if resume_intent is not None:
                    resume_intent.state = "RECOVERY_REQUIRED"
            _event(db, run.id, "RUN_FAILED", {"error_code": run.error_code})
            _audit(
                db,
                actor="worker",
                action="RUN_FAILED",
                resource_type="run",
                resource_id=run.id,
                correlation_id=run.id,
                payload={"error_code": run.error_code},
                result="FAILED",
            )
            db.commit()

    def _publish_candidate(
        self,
        job: ClaimedJob,
        *,
        run: Run,
        contract: DatasetContract,
        report: Any,
        candidate: tuple[dict[str, Any], ...],
        expected_base_snapshot_id: str | None,
    ) -> None:
        if self.publisher is None:
            self._mark_without_publisher(job)
            return
        table = candidate_table(contract, candidate)
        with self.session_factory() as db:
            current_run = db.get(Run, run.id)
            current_job = db.get(Job, job.id)
            if current_run is None or current_job is None:
                return
            current_run.status = "PUBLISHING"
            current_run.state_version += 1
            current_run.updated_at = timestamp()
            _event(
                db,
                current_run.id,
                "PUBLICATION_STARTING",
                {"candidate_hash": report.candidate_hash},
            )
            db.commit()
        try:
            with self._publisher_lock:
                result = self.publisher.publish(
                    dataset_id=run.dataset_id,
                    run_id=run.id,
                    contract=contract,
                    candidate=table,
                    candidate_hash=report.candidate_hash,
                    expected_base_snapshot_id=expected_base_snapshot_id,
                )
        except StaleBaseSnapshotError:
            self._fail_job(job, "STALE_APPROVAL_BASE")
            return
        except Exception as exc:
            LOGGER.exception(
                json.dumps(
                    {
                        "event": "publication_recovery_required",
                        "run_id": run.id,
                        "error_type": type(exc).__name__,
                    }
                )
            )
            with self.session_factory() as db:
                current_run = db.get(Run, run.id)
                current_job = db.get(Job, job.id)
                if current_run is not None and current_job is not None:
                    current_run.status = "RECOVERY_REQUIRED"
                    current_run.state_version += 1
                    current_run.updated_at = timestamp()
                    current_run.error_code = "PUBLICATION_OUTCOME_AMBIGUOUS"
                    current_job.state = "FAILED"
                    current_job.last_error_code = current_run.error_code
                    current_job.lease_owner = None
                    current_job.lease_until = None
                    _event(
                        db,
                        run.id,
                        "RECOVERY_REQUIRED",
                        {
                            "error_code": current_run.error_code,
                            "error_type": type(exc).__name__,
                        },
                    )
                    db.commit()
            return
        if (
            result.row_count != report.candidate_rows
            or result.candidate_hash != report.candidate_hash
        ):
            with self.session_factory() as db:
                current_run = db.get(Run, run.id)
                current_job = db.get(Job, job.id)
                if current_run is not None and current_job is not None:
                    current_run.status = "RECOVERY_REQUIRED"
                    current_run.state_version += 1
                    current_run.updated_at = timestamp()
                    current_run.error_code = "PUBLICATION_VERIFICATION_MISMATCH"
                    current_job.state = "FAILED"
                    current_job.last_error_code = current_run.error_code
                    current_job.lease_owner = None
                    current_job.lease_until = None
                    _event(db, run.id, "RECOVERY_REQUIRED", {"error_code": current_run.error_code})
                    db.commit()
            return
        try:
            self._publish_gold(run.id, run.dataset_id, result.snapshot_id, result.candidate_hash)
        except Exception as exc:
            LOGGER.exception("Gold publication requires recovery", exc_info=exc)
            self._fail_job(job, "GOLD_PUBLICATION_RECOVERY_REQUIRED")
            return
        with self.session_factory() as db:
            current_run = db.get(Run, run.id)
            current_job = db.get(Job, job.id)
            if current_run is None or current_job is None:
                return
            counts = json.loads(current_run.counts_json or "{}")
            counts["published_rows"] = result.row_count
            current_run.counts_json = json.dumps(counts, sort_keys=True)
            current_run.status = "SUCCEEDED"
            current_run.state_version += 1
            current_run.updated_at = timestamp()
            current_run.finished_at = current_run.updated_at
            current_run.error_code = None
            current_job.state = "DONE"
            current_job.lease_owner = None
            current_job.lease_until = None
            publication = db.scalar(select(Publication).where(Publication.run_id == run.id))
            if publication is not None:
                publication.state = "COMMITTED"
                publication.snapshot_id = result.snapshot_id
                publication.snapshot_sequence_json = json.dumps(result.snapshot_sequence)
                publication.committed_at = current_run.finished_at
            resume_intent = db.scalar(
                select(ResumeIntent)
                .join(Approval, Approval.id == ResumeIntent.approval_id)
                .where(ResumeIntent.run_id == run.id, ResumeIntent.state == "CLAIMED")
                .order_by(ResumeIntent.created_at.desc())
                .limit(1)
            )
            if resume_intent is not None:
                resume_intent.state = "DONE"
            _event(
                db,
                run.id,
                "RUN_SUCCEEDED",
                {
                    "status": "SUCCEEDED",
                    "published_rows": result.row_count,
                    "snapshot_id": result.snapshot_id,
                    "snapshot_sequence": list(result.snapshot_sequence),
                },
            )
            _audit(
                db,
                actor="worker",
                action="ICEBERG_PUBLICATION_COMMITTED",
                resource_type="run",
                resource_id=run.id,
                correlation_id=run.id,
                payload={
                    "snapshot_id": result.snapshot_id,
                    "snapshot_sequence": list(result.snapshot_sequence),
                    "published_rows": result.row_count,
                    "candidate_hash": result.candidate_hash,
                },
            )
            db.commit()

    def _process_job(self, job: ClaimedJob) -> None:
        try:
            with self.session_factory() as db:
                run, upload, contract, contract_record, raw = self._load_run_material(
                    db, job.run_id
                )
                raw_format = upload.format
            report, candidate = run_quality_pipeline(
                raw,
                raw_format,
                contract,
                max_upload_bytes=self.settings.max_upload_bytes,
            )
            if report.input_sha256 != upload.sha256:
                raise IngestionError("RAW_HASH_MISMATCH", "pipeline input hash changed")
            quality_candidate_hash = report.candidate_hash
            table = candidate_table(contract, candidate)
            schema_fp = schema_fingerprint(iceberg_schema_from_contract(contract))
            canonical_hash = canonical_candidate_hash(table, schema_fp)
            report = report.model_copy(update={"candidate_hash": canonical_hash})
            if report.candidate_rows == 0:
                raise IngestionError("EMPTY_CANDIDATE", "empty candidates cannot be published")
            agent_workflow = self._execute_agent_workflow(run.id, contract, report)
            self._record_agent_execution(run.id, agent_workflow)
            expected_base_snapshot_id: str | None = None
            if job.kind == "APPROVAL_RESUME":
                with self.session_factory() as db:
                    intent = db.scalar(
                        select(ResumeIntent)
                        .where(ResumeIntent.run_id == run.id, ResumeIntent.state == "CLAIMED")
                        .order_by(ResumeIntent.created_at.desc())
                        .limit(1)
                    )
                    approval = db.get(Approval, intent.approval_id) if intent else None
                    proposal = db.get(Proposal, approval.proposal_id) if approval else None
                    if (
                        intent is None
                        or approval is None
                        or proposal is None
                        or approval.decision != "APPROVE"
                        or proposal.status != "APPROVED"
                        or proposal.input_hash != report.input_sha256
                        or proposal.candidate_hash != report.candidate_hash
                        or proposal.contract_hash != contract_record.contract_hash
                    ):
                        raise IngestionError("STALE_APPROVAL", "approval binding no longer matches")
                    if report.pending_review_rows:
                        approved_ordinals = {
                            ordinal
                            for operation in json.loads(proposal.operations_json)
                            if operation.get("type") == "quarantine_by_rule"
                            for ordinal in operation.get("row_ordinals", [])
                        }
                        pending_ordinals = {
                            row.ordinal
                            for row in report.dispositions
                            if row.disposition == "PENDING_REVIEW"
                        }
                        if approved_ordinals != pending_ordinals:
                            raise IngestionError("STALE_APPROVAL", "approved disposition changed")
                        rules_by_ordinal: dict[int, set[str]] = {}
                        for violation in report.violations:
                            rules_by_ordinal.setdefault(violation.ordinal, set()).add(
                                violation.rule_id
                            )
                        for operation in json.loads(proposal.operations_json):
                            if operation.get("type") != "quarantine_by_rule":
                                raise IngestionError(
                                    "UNSAFE_APPROVAL", "approved operation is not allowlisted"
                                )
                            rule_id = operation.get("rule_id")
                            for ordinal in operation.get("row_ordinals", []):
                                if rule_id not in rules_by_ordinal.get(int(ordinal), set()):
                                    raise IngestionError(
                                        "STALE_APPROVAL", "approved row no longer matches rule"
                                    )
                    else:
                        approved_ordinals = set()
                    expected_base_snapshot_id = json.loads(proposal.simulation_json).get(
                        "expected_base_snapshot_id"
                    )
                    checkpoint_args = (
                        run.id,
                        proposal.id,
                        proposal.revision,
                        proposal.proposal_hash,
                        approval.id,
                    )
                try:
                    asyncio.run(self._resume_approval_checkpoint(*checkpoint_args))
                except Exception:
                    self._mark_checkpoint_recovery(run.id, "APPROVAL_CHECKPOINT_MISMATCH")
                    raise IngestionError(
                        "APPROVAL_CHECKPOINT_MISMATCH", "checkpoint needs recovery"
                    ) from None
            elif report.status == "REVIEW_REQUIRED":
                if self.publisher is not None:
                    expected_base_snapshot_id = self.publisher.current_snapshot_id(run.dataset_id)
            manifest = self._save_candidate(
                run.id, contract, report, candidate, quality_candidate_hash
            )
            manifest["agent_workflow"] = agent_workflow
            if report.pending_review_rows:
                if job.kind == "APPROVAL_RESUME":
                    parsed = parse_source(raw, raw_format)
                    quarantine_bytes = quarantine_csv_bytes(
                        parsed.headers,
                        parsed.rows,
                        tuple(
                            (item.ordinal, tuple(item.issue_codes))
                            for item in report.dispositions
                            if item.ordinal in approved_ordinals
                        ),
                    )
                    quarantine_path = write_artifact(
                        self.settings.data_root,
                        Path("artifacts") / "runs" / run.id / "quarantine.csv",
                        quarantine_bytes,
                    )
                    report = report.model_copy(
                        update={
                            "status": "READY",
                            "pending_review_rows": 0,
                            "dispositions": [
                                item.model_copy(update={"disposition": "QUARANTINED"})
                                if item.ordinal in approved_ordinals
                                else item
                                for item in report.dispositions
                            ],
                        }
                    )
                    manifest["quarantine_path"] = quarantine_path
                    manifest["quarantine_rows"] = len(approved_ordinals)
                    manifest["quarantine_file_sha256"] = hashlib.sha256(
                        quarantine_bytes
                    ).hexdigest()
                    report = report.model_copy(update={"pending_review_rows": 0})
                else:
                    self._record_waiting_approval(
                        job,
                        report=report,
                        manifest=manifest,
                        contract_record=contract_record,
                        expected_base_snapshot_id=expected_base_snapshot_id,
                    )
                    return
            verification = verify_candidate(raw, raw_format, report, table, schema_fp)
            manifest["verification"] = verification
            with self.session_factory() as db:
                current_run = db.get(Run, run.id)
                if current_run is not None:
                    current_run.counts_json = json.dumps(
                        {
                            "raw_rows": report.raw_rows,
                            "duplicate_rows": report.exact_duplicate_rows,
                            "unique_rows": report.unique_rows,
                            "candidate_rows": report.candidate_rows,
                            "quarantined_rows": sum(
                                item.disposition == "QUARANTINED" for item in report.dispositions
                            ),
                            "pending_review_rows": 0,
                        },
                        sort_keys=True,
                    )
                    current_run.candidate_hash = report.candidate_hash
                    current_run.report_json = json.dumps(
                        {"report": report.model_dump(mode="json"), "manifest": manifest},
                        ensure_ascii=False,
                        sort_keys=True,
                    )
                    current_run.status = "VERIFYING"
                    current_run.state_version += 1
                    current_run.updated_at = timestamp()
                    _event(
                        db, run.id, "CANDIDATE_VERIFIED", {"candidate_hash": report.candidate_hash}
                    )
                    db.commit()
            if job.kind != "APPROVAL_RESUME" and self.publisher is not None:
                expected_base_snapshot_id = self.publisher.current_snapshot_id(run.dataset_id)
            self._publish_candidate(
                job,
                run=run,
                contract=contract,
                report=report,
                candidate=candidate,
                expected_base_snapshot_id=expected_base_snapshot_id,
            )
        except (IngestionError, QualityError) as exc:
            error_code = getattr(exc, "code", "QUALITY_FAILED")
            self._fail_job(job, error_code)
        except Exception as exc:
            LOGGER.exception(
                json.dumps(
                    {
                        "event": "worker_job_failed",
                        "run_id": job.run_id,
                        "error_type": type(exc).__name__,
                    }
                )
            )
            self._fail_job(job, "WORKER_INTERNAL_ERROR")

    def _fail_job(self, job: ClaimedJob, error_code: str) -> None:
        with self.session_factory() as db:
            run = db.get(Run, job.run_id)
            current_job = db.get(Job, job.id)
            if run is None or current_job is None:
                return
            if run.status == "PUBLISHING" and error_code != "STALE_APPROVAL_BASE":
                run.status = "RECOVERY_REQUIRED"
            elif run.status != "RECOVERY_REQUIRED":
                run.status = "FAILED"
                run.finished_at = timestamp()
            run.state_version += 1
            run.updated_at = timestamp()
            run.error_code = error_code
            current_job.state = "FAILED"
            current_job.last_error_code = error_code
            current_job.lease_owner = None
            current_job.lease_until = None
            _event(db, run.id, "RUN_FAILED", {"error_code": error_code})
            if job.kind == "APPROVAL_RESUME":
                resume_intent = db.scalar(
                    select(ResumeIntent).where(
                        ResumeIntent.run_id == run.id, ResumeIntent.state == "CLAIMED"
                    )
                )
                if resume_intent is not None:
                    resume_intent.state = "RECOVERY_REQUIRED"
            _audit(
                db,
                actor="worker",
                action="RUN_FAILED",
                resource_type="run",
                resource_id=run.id,
                correlation_id=run.id,
                payload={"error_code": error_code},
                result="FAILED",
            )
            db.commit()

    def run_once(self) -> bool:
        claimed = self._claim_job()
        if claimed is None:
            return False
        self._active.add(claimed.id)
        try:
            self._process_job(claimed)
        finally:
            self._active.discard(claimed.id)
        return True

    def run_forever(self) -> None:
        with self._lock:
            self._recover_after_lock()
            self._write_heartbeat("RUNNING")
            last_heartbeat = time.monotonic()
            last_intake = time.monotonic() - 10
            with ThreadPoolExecutor(
                max_workers=self.slots, thread_name_prefix="veriforge-job"
            ) as pool:
                futures: dict[Future[None], str] = {}
                while not self._stop.is_set():
                    if self._stop_path.exists():
                        self.request_stop()
                        break
                    if time.monotonic() - last_intake >= 10:
                        try:
                            self._schedules.tick()
                            self._intake.tick()
                        except Exception:
                            LOGGER.exception("periodic_intake_failed")
                        last_intake = time.monotonic()
                    done = [future for future in futures if future.done()]
                    for future in done:
                        futures.pop(future)
                        future.result()
                    while len(futures) < self.slots and not self._stop.is_set():
                        claimed = self._claim_job()
                        if claimed is None:
                            break
                        self._active.add(claimed.id)
                        future = pool.submit(self._process_and_clear, claimed)
                        futures[future] = claimed.id
                    if time.monotonic() - last_heartbeat >= 10:
                        self._heartbeat_leases()
                        self._write_heartbeat("RUNNING")
                        last_heartbeat = time.monotonic()
                    time.sleep(0.2)
                for future in futures:
                    future.result()
            self._write_heartbeat("STOPPED")
            self._stop_path.unlink(missing_ok=True)

    def _process_and_clear(self, claimed: ClaimedJob) -> None:
        try:
            self._process_job(claimed)
        finally:
            self._active.discard(claimed.id)


def main() -> int:
    from veriforge.persistence.db import make_engine, make_session_factory

    settings = Settings.from_env()
    engine = make_engine(settings.database_path)
    intent_connection = sqlite3.connect(settings.database_path, timeout=5, check_same_thread=False)
    intent_connection.row_factory = sqlite3.Row
    intent_connection.execute("PRAGMA foreign_keys = ON")
    intent_connection.execute("PRAGMA busy_timeout = 5000")
    publisher = IcebergPublisher(
        LocalSqlCatalogConfig(
            catalog_name=catalog_name_for_root(settings.data_root),
            catalog_database=settings.data_root / "catalog" / "catalog.sqlite",
            warehouse=settings.data_root / "warehouse",
        ),
        SqlitePublicationIntentRepository(intent_connection),
    )
    worker = VeriForgeWorker(settings, make_session_factory(engine), publisher=publisher)
    try:
        worker.run_forever()
    except KeyboardInterrupt:
        worker.request_stop()
    finally:
        intent_connection.close()
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
