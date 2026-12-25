from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, literal_column, select, text
from sqlalchemy.orm import Session, sessionmaker

from lakeguard.api.security import parse_timestamp, timestamp, utc_now
from lakeguard.persistence.models import (
    AuditEvent,
    Contract,
    Dataset,
    Job,
    Run,
    RunEvent,
    Schedule,
    Upload,
)

ACTIVE_STATES = (
    "QUEUED",
    "RUNNING",
    "WAITING_APPROVAL",
    "VERIFYING",
    "PUBLISHING",
    "RETRY_WAIT",
    "RECOVERY_REQUIRED",
)
QUEUE_LIMIT = 100


@dataclass(frozen=True)
class AdmissionResult:
    dataset_id: str
    status: str
    run_id: str | None = None


def run_fingerprint(dataset_id: str, upload_sha256: str, contract_hash: str) -> str:
    payload = {
        "dataset_id": dataset_id,
        "upload_sha256": upload_sha256,
        "contract_hash": contract_hash,
        "pipeline_version": "1",
        "run_revision": 0,
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def admit_automatic_run(
    db: Session, *, dataset: Dataset, upload: Upload, now: datetime, source: str
) -> AdmissionResult:
    """Admit within the caller's BEGIN IMMEDIATE transaction. The caller commits."""
    contract = db.scalar(
        select(Contract).where(
            Contract.dataset_id == dataset.id,
            Contract.version == dataset.active_contract_version,
        )
    )
    if dataset.status != "ACTIVE" or contract is None or upload.dataset_id != dataset.id:
        return AdmissionResult(dataset.id, "UNAVAILABLE")
    fingerprint = run_fingerprint(dataset.id, upload.sha256, contract.contract_hash)
    existing = db.scalar(select(Run).where(Run.fingerprint == fingerprint))
    if existing is not None:
        return AdmissionResult(dataset.id, "DUPLICATE", existing.id)
    active = db.scalar(
        select(Run.id).where(Run.dataset_id == dataset.id, Run.status.in_(ACTIVE_STATES)).limit(1)
    )
    if active is not None:
        return AdmissionResult(dataset.id, "DATASET_BUSY")
    queued = db.scalar(
        select(func.count()).select_from(Job).where(Job.state.in_(("QUEUED", "RETRY_WAIT")))
    )
    if (queued or 0) >= QUEUE_LIMIT:
        return AdmissionResult(dataset.id, "QUEUE_FULL")
    run_id = str(uuid.uuid4())
    created = timestamp(now)
    db.add(
        Run(
            id=run_id,
            dataset_id=dataset.id,
            upload_id=upload.id,
            contract_id=contract.id,
            fingerprint=fingerprint,
            status="QUEUED",
            state_version=0,
            run_revision=0,
            mode="rules",
            created_at=created,
            updated_at=created,
        )
    )
    db.flush()
    db.add_all(
        [
            Job(
                id=str(uuid.uuid4()),
                run_id=run_id,
                kind="PROCESS",
                attempt_group=0,
                state="QUEUED",
                attempts=0,
                available_at=created,
            ),
            RunEvent(
                id=str(uuid.uuid4()),
                run_id=run_id,
                seq=1,
                event_type="RUN_QUEUED",
                payload_json=json.dumps({"status": "QUEUED", "source": source}),
                occurred_at=created,
            ),
            AuditEvent(
                id=str(uuid.uuid4()),
                actor_id="worker",
                action="RUN_ADMITTED",
                resource_type="run",
                resource_id=run_id,
                correlation_id=run_id,
                result="ACCEPTED",
                payload_json=json.dumps(
                    {
                        "dataset_id": dataset.id,
                        "upload_id": upload.id,
                        "source": source,
                    },
                    sort_keys=True,
                ),
                occurred_at=created,
            ),
        ]
    )
    db.flush()
    return AdmissionResult(dataset.id, "QUEUED", run_id)


class ScheduleService:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self.session_factory = session_factory

    def configure(
        self, dataset_id: str, *, enabled: bool, interval_seconds: int, now: datetime | None = None
    ) -> Schedule:
        if interval_seconds < 60:
            raise ValueError("schedule interval must be at least 60 seconds")
        now = now or utc_now()
        with self.session_factory() as db:
            db.execute(text("BEGIN IMMEDIATE"))
            dataset = db.get(Dataset, dataset_id)
            if dataset is None or dataset.status != "ACTIVE":
                raise ValueError("active dataset not found")
            schedule = db.scalar(select(Schedule).where(Schedule.dataset_id == dataset_id))
            if schedule is None:
                schedule = Schedule(id=str(uuid.uuid4()), dataset_id=dataset_id)
                db.add(schedule)
            changed = not schedule.enabled or schedule.interval_seconds != interval_seconds
            schedule.enabled = int(enabled)
            schedule.interval_seconds = interval_seconds
            if enabled and (changed or schedule.next_due_at is None):
                schedule.next_due_at = timestamp(now + timedelta(seconds=interval_seconds))
            elif not enabled:
                schedule.next_due_at = None
            db.commit()
            return schedule

    def tick(self, now: datetime | None = None) -> list[AdmissionResult]:
        now = now or utc_now()
        with self.session_factory() as db:
            due_ids = list(
                db.scalars(
                    select(Schedule.id)
                    .where(Schedule.enabled == 1, Schedule.next_due_at <= timestamp(now))
                    .order_by(Schedule.next_due_at, Schedule.id)
                )
            )
        results = []
        for schedule_id in due_ids:
            with self.session_factory() as db:
                db.execute(text("BEGIN IMMEDIATE"))
                schedule = db.get(Schedule, schedule_id)
                if (
                    schedule is None
                    or not schedule.enabled
                    or schedule.next_due_at is None
                    or schedule.next_due_at > timestamp(now)
                ):
                    db.commit()
                    continue
                dataset = db.get(Dataset, schedule.dataset_id)
                upload = db.scalar(
                    select(Upload)
                    .where(Upload.dataset_id == schedule.dataset_id)
                    .order_by(Upload.created_at.desc(), literal_column("uploads.rowid").desc())
                    .limit(1)
                )
                if dataset is None or dataset.status != "ACTIVE" or upload is None:
                    result = AdmissionResult(schedule.dataset_id, "UNAVAILABLE")
                else:
                    result = admit_automatic_run(
                        db, dataset=dataset, upload=upload, now=now, source="schedule"
                    )
                if result.status in {"QUEUED", "DUPLICATE"}:
                    due = parse_timestamp(schedule.next_due_at)
                    periods = int((now - due).total_seconds() // schedule.interval_seconds) + 1
                    schedule.next_due_at = timestamp(
                        due + timedelta(seconds=periods * schedule.interval_seconds)
                    )
                    schedule.last_trigger_at = timestamp(now)
                db.commit()
                results.append(result)
        return results
