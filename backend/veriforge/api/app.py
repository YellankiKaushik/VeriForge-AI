from __future__ import annotations

import base64
import hashlib
import hmac
import json
import sqlite3
import uuid
from contextlib import asynccontextmanager, closing, contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from fastapi.responses import Response as HttpResponse
from sqlalchemy import Select, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from veriforge.api.schemas import (
    ApprovalDecisionRequest,
    ApprovalDecisionResponse,
    ApprovalListResponse,
    ApprovalPreview,
    ApprovalProposalResponse,
    DatasetCreateRequest,
    DatasetListResponse,
    DatasetResponse,
    EventListResponse,
    EventResponse,
    LoginRequest,
    RunCreateRequest,
    RunResponse,
    ScheduleRequest,
    UploadResponse,
)
from veriforge.api.security import (
    SlidingWindowLimiter,
    new_session,
    parse_timestamp,
    read_bootstrap_secret,
    sha256_text,
    timestamp,
    utc_now,
    validate_csrf,
    verify_origin,
)
from veriforge.config import Settings
from veriforge.ingestion.parser import IngestionError, parse_source
from veriforge.ingestion.storage import store_raw_bytes
from veriforge.jobs.scheduler import ACTIVE_STATES, ScheduleService
from veriforge.lakehouse.catalog import LocalSqlCatalogConfig, catalog_name_for_root
from veriforge.lakehouse.intents import SqlitePublicationIntentRepository
from veriforge.lakehouse.publisher import IcebergPublisher, table_identifier_for_dataset
from veriforge.persistence.db import database_ready, make_engine, make_session_factory
from veriforge.persistence.models import (
    Approval,
    AuditEvent,
    Contract,
    Dataset,
    IdempotencyKey,
    Job,
    OperatorSession,
    Proposal,
    Publication,
    ResumeIntent,
    Run,
    RunEvent,
    Schedule,
    Upload,
)
from veriforge.quality.export import candidate_csv_bytes


def _hash_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _json_hash(value: Any) -> str:
    return _hash_bytes(
        json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    )


def _encode_cursor(value: str) -> str:
    return base64.urlsafe_b64encode(value.encode("utf-8")).decode("ascii").rstrip("=")


def _decode_cursor(value: str | None) -> str | None:
    if not value:
        return None
    if len(value) > 256:
        raise HTTPException(status_code=422, detail="invalid_cursor")
    try:
        return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4)).decode("utf-8")
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=422, detail="invalid_cursor") from exc


def _get_idempotency(
    db: Session, *, actor: str, route: str, key: str, request_hash: str
) -> JSONResponse | None:
    if not key or len(key) > 128:
        raise HTTPException(status_code=400, detail="idempotency_key_required")
    existing = db.get(IdempotencyKey, (actor, route, key))
    if existing is not None:
        if existing.expires_at <= timestamp():
            db.delete(existing)
            db.flush()
        elif existing.request_hash != request_hash:
            raise HTTPException(status_code=409, detail="idempotency_key_payload_conflict")
        elif existing.state == "COMPLETE" and existing.response_json is not None:
            return JSONResponse(
                status_code=existing.response_status or 200,
                content=json.loads(existing.response_json),
            )
        else:
            raise HTTPException(status_code=409, detail="command_in_progress")
    db.add(
        IdempotencyKey(
            actor_id=actor,
            route=route,
            key=key,
            request_hash=request_hash,
            state="IN_PROGRESS",
            expires_at=timestamp(utc_now() + timedelta(days=7)),
        )
    )
    db.flush()
    return None


def _complete_idempotency(
    db: Session,
    *,
    actor: str,
    route: str,
    key: str,
    response_status: int,
    response_body: dict[str, Any],
) -> None:
    record = db.get(IdempotencyKey, (actor, route, key))
    if record is None:
        raise RuntimeError("idempotency reservation disappeared within transaction")
    record.state = "COMPLETE"
    record.response_status = response_status
    record.response_json = json.dumps(response_body, ensure_ascii=False, separators=(",", ":"))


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


def _dataset_response(dataset: Dataset, contract: Contract) -> DatasetResponse:
    return DatasetResponse(
        id=dataset.id,
        dataset_id=dataset.id,
        name=dataset.name,
        status=dataset.status,
        contract_version=contract.version,
        contract_hash=contract.contract_hash,
        created_at=dataset.created_at,
    )


def _run_response(run: Run) -> RunResponse:
    return RunResponse(
        run_id=run.id,
        dataset_id=run.dataset_id,
        status=run.status,
        counts=json.loads(run.counts_json) if run.counts_json else None,
        mode=run.mode,
        error_code=run.error_code,
        created_at=run.created_at,
        finished_at=run.finished_at,
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or Settings.from_env()
    engine = make_engine(app_settings.database_path)
    session_factory = make_session_factory(engine)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        engine.dispose()

    app = FastAPI(
        title="VeriForge AI",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.settings = app_settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.rate_limiter = SlidingWindowLimiter()

    @app.middleware("http")
    async def enforce_upload_request_limit(request: Request, call_next):
        path = request.url.path
        is_upload = (
            request.method == "POST"
            and path.startswith("/api/v1/datasets/")
            and path.endswith("/uploads")
        )
        if is_upload:
            content_length = request.headers.get("content-length")
            if content_length is None:
                return JSONResponse(status_code=411, content={"detail": "content_length_required"})
            try:
                request_bytes = int(content_length)
            except ValueError:
                return JSONResponse(status_code=400, content={"detail": "invalid_content_length"})
            if request_bytes < 0:
                return JSONResponse(status_code=400, content={"detail": "invalid_content_length"})
            if request_bytes > app_settings.max_upload_bytes + 64 * 1024:
                return JSONResponse(status_code=413, content={"detail": "upload_too_large"})
        return await call_next(request)

    def get_db() -> Session:
        with session_factory() as db:
            yield db

    def current_operator(request: Request, db: Session = Depends(get_db)) -> OperatorSession:
        token = request.cookies.get(app_settings.cookie_name)
        if not token:
            raise HTTPException(status_code=401, detail="authentication_required")
        record = db.get(OperatorSession, sha256_text(token))
        if record is None or record.revoked_at:
            raise HTTPException(status_code=401, detail="authentication_required")
        now = utc_now()
        if parse_timestamp(record.expires_at) <= now:
            raise HTTPException(status_code=401, detail="session_expired")
        if (
            parse_timestamp(record.last_seen_at)
            + timedelta(seconds=app_settings.session_idle_seconds)
            <= now
        ):
            record.revoked_at = timestamp(now)
            db.commit()
            raise HTTPException(status_code=401, detail="session_expired")
        key = f"session:{record.id_hash}:{'read' if request.method in {'GET', 'HEAD'} else 'write'}"
        maximum = 60 if request.method in {"GET", "HEAD"} else 10
        app.state.rate_limiter.check(key, maximum)
        record.last_seen_at = timestamp(now)
        db.commit()
        return record

    def csrf_operator(
        request: Request,
        record: OperatorSession = Depends(current_operator),
    ) -> OperatorSession:
        verify_origin(request, app_settings.allowed_origin)
        validate_csrf(
            record,
            request.headers.get("x-csrf-token") or request.headers.get("x-veriforge-csrf"),
        )
        return record

    @app.get("/health/live")
    def liveness() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/health/ready")
    @app.get("/api/v1/health/ready")
    def readiness(request: Request) -> JSONResponse:
        db_ready = database_ready(engine)
        heartbeat_ready = False
        heartbeat_path = app_settings.data_root / "runtime" / "worker-heartbeat.json"
        try:
            if heartbeat_path.is_file() and not heartbeat_path.is_symlink():
                heartbeat = json.loads(heartbeat_path.read_text(encoding="utf-8"))
                heartbeat_ready = heartbeat.get(
                    "status"
                ) == "RUNNING" and utc_now() - parse_timestamp(
                    heartbeat["heartbeat_at"]
                ) <= timedelta(seconds=30)
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
            heartbeat_ready = False
        body = {
            "status": "ready" if db_ready and heartbeat_ready else "not_ready",
            "dependencies": {
                "operational_db": "ready" if db_ready else "unavailable",
                "worker": "ready" if heartbeat_ready else "unavailable",
            },
        }
        if request.url.path.startswith("/api/"):
            body = {
                "status": body["status"],
                "dependencies": {
                    "operational_db": {"status": "ready" if db_ready else "unavailable"},
                    "worker": {"status": "ready" if heartbeat_ready else "unavailable"},
                },
                "worker": {
                    "status": "RUNNING" if heartbeat_ready else "UNAVAILABLE",
                    "heartbeat_at": heartbeat.get("heartbeat_at") if heartbeat_ready else None,
                },
                "provider": {
                    "mode": app_settings.agent_provider,
                    "status": "rules available"
                    if app_settings.agent_provider == "rules"
                    else "not probed",
                    "model": app_settings.ollama_model or None,
                },
            }
        return JSONResponse(status_code=200 if db_ready and heartbeat_ready else 503, content=body)

    @app.post("/api/v1/session", status_code=204)
    def login(
        payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)
    ) -> None:
        verify_origin(request, app_settings.allowed_origin)
        client_host = request.client.host if request.client else "unknown"
        app.state.rate_limiter.check(f"login:{client_host}", 5)
        expected = read_bootstrap_secret(app_settings)
        if not expected or not hmac.compare_digest(expected, payload.bootstrap_secret):
            raise HTTPException(status_code=401, detail="invalid_credentials")
        token, csrf_token, record = new_session(app_settings)
        db.add(record)
        _audit(
            db,
            actor=record.actor_id,
            action="SESSION_LOGIN",
            resource_type="session",
            resource_id=record.id_hash,
            correlation_id=str(uuid.uuid4()),
            payload={},
        )
        db.commit()
        response.set_cookie(
            app_settings.cookie_name,
            token,
            httponly=True,
            secure=False,
            samesite="strict",
            max_age=app_settings.session_absolute_seconds,
            path="/",
        )
        response.headers["X-VeriForge-CSRF"] = csrf_token
        response.headers["X-CSRF-Token"] = csrf_token

    @app.post("/api/v1/logout", status_code=204)
    @app.delete("/api/v1/session", status_code=204)
    def logout(
        response: Response,
        record: OperatorSession = Depends(csrf_operator),
        db: Session = Depends(get_db),
    ) -> None:
        record.revoked_at = timestamp()
        _audit(
            db,
            actor=record.actor_id,
            action="SESSION_LOGOUT",
            resource_type="session",
            resource_id=record.id_hash,
            correlation_id=str(uuid.uuid4()),
            payload={},
        )
        db.commit()
        response.delete_cookie(app_settings.cookie_name, path="/", httponly=True, samesite="strict")

    @app.post("/api/v1/datasets", status_code=201, response_model=DatasetResponse)
    def create_dataset(
        payload: DatasetCreateRequest,
        db: Session = Depends(get_db),
        operator: OperatorSession = Depends(csrf_operator),
        idempotency_key: str = Header(alias="Idempotency-Key"),
    ) -> DatasetResponse | JSONResponse:
        normalized = payload.name.strip().casefold()
        display_name = payload.name.strip()
        if not normalized:
            raise HTTPException(status_code=422, detail="dataset_name_required")
        contract_body = payload.contract.model_dump(mode="json", by_alias=True, exclude_none=True)
        contract_json = json.dumps(
            contract_body, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        contract_hash = _hash_bytes(contract_json.encode("utf-8"))
        request_hash = _json_hash({"name": display_name, "contract": contract_body})
        route = "POST:/api/v1/datasets"
        replay = _get_idempotency(
            db,
            actor=operator.actor_id,
            route=route,
            key=idempotency_key,
            request_hash=request_hash,
        )
        if replay is not None:
            db.rollback()
            return replay
        dataset_id = str(uuid.uuid4())
        created = timestamp()
        contract_id = str(uuid.uuid4())
        dataset = Dataset(
            id=dataset_id,
            name=display_name,
            normalized_name=normalized,
            status="ACTIVE",
            active_contract_version=1,
            created_at=created,
        )
        contract = Contract(
            id=contract_id,
            dataset_id=dataset_id,
            version=1,
            body_json=contract_json,
            contract_hash=contract_hash,
            created_at=created,
        )
        response_body = {
            "id": dataset_id,
            "dataset_id": dataset_id,
            "name": display_name,
            "status": "ACTIVE",
            "contract_version": 1,
            "contract_hash": contract_hash,
            "created_at": created,
            "contract": None,
            "schedule": None,
        }
        try:
            db.add(dataset)
            db.flush()
            db.add(contract)
            _audit(
                db,
                actor=operator.actor_id,
                action="DATASET_CREATE",
                resource_type="dataset",
                resource_id=dataset_id,
                correlation_id=dataset_id,
                payload={"contract_version": 1, "contract_hash": contract_hash},
            )
            _complete_idempotency(
                db,
                actor=operator.actor_id,
                route=route,
                key=idempotency_key,
                response_status=201,
                response_body=response_body,
            )
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            if "normalized_name" in str(exc).casefold():
                raise HTTPException(status_code=409, detail="dataset_name_conflict") from exc
            raise HTTPException(status_code=409, detail="dataset_conflict") from exc
        return DatasetResponse.model_validate(response_body)

    @app.get("/api/v1/datasets", response_model=DatasetListResponse)
    def list_datasets(
        limit: int = 50,
        cursor: str | None = None,
        db: Session = Depends(get_db),
        _operator: OperatorSession = Depends(current_operator),
    ) -> DatasetListResponse:
        if not 1 <= limit <= 100:
            raise HTTPException(status_code=422, detail="invalid_limit")
        after_id = _decode_cursor(cursor)
        statement: Select[tuple[Dataset]] = select(Dataset).order_by(Dataset.id).limit(limit + 1)
        if after_id:
            statement = statement.where(Dataset.id > after_id)
        rows = list(db.scalars(statement))
        has_more = len(rows) > limit
        rows = rows[:limit]
        items: list[DatasetResponse] = []
        for dataset in rows:
            contract = db.scalar(
                select(Contract).where(
                    Contract.dataset_id == dataset.id,
                    Contract.version == dataset.active_contract_version,
                )
            )
            if contract:
                items.append(_dataset_response(dataset, contract))
        return DatasetListResponse(
            items=items,
            next_cursor=_encode_cursor(rows[-1].id) if has_more and rows else None,
        )

    @app.get("/api/v1/datasets/{dataset_id}", response_model=DatasetResponse)
    def get_dataset(
        dataset_id: str,
        db: Session = Depends(get_db),
        _operator: OperatorSession = Depends(current_operator),
    ) -> DatasetResponse:
        dataset = db.get(Dataset, dataset_id)
        if dataset is None:
            raise HTTPException(status_code=404, detail="dataset_not_found")
        contract = db.scalar(
            select(Contract).where(
                Contract.dataset_id == dataset.id,
                Contract.version == dataset.active_contract_version,
            )
        )
        if contract is None:
            raise HTTPException(status_code=503, detail="active_contract_missing")
        response = _dataset_response(dataset, contract)
        response.contract = json.loads(contract.body_json)
        schedule = db.scalar(select(Schedule).where(Schedule.dataset_id == dataset.id))
        if schedule:
            response.schedule = {
                "enabled": bool(schedule.enabled),
                "interval_seconds": schedule.interval_seconds,
                "next_due_at": schedule.next_due_at,
            }
        return response

    @app.put("/api/v1/datasets/{dataset_id}/schedule")
    def configure_schedule(
        dataset_id: str,
        payload: ScheduleRequest,
        db: Session = Depends(get_db),
        operator: OperatorSession = Depends(csrf_operator),
    ) -> dict[str, Any]:
        if db.get(Dataset, dataset_id) is None:
            raise HTTPException(status_code=404, detail="dataset_not_found")
        schedule = ScheduleService(session_factory).configure(
            dataset_id, enabled=payload.enabled, interval_seconds=payload.interval_seconds
        )
        _audit(
            db,
            actor=operator.actor_id,
            action="SCHEDULE_CONFIGURED",
            resource_type="dataset",
            resource_id=dataset_id,
            correlation_id=dataset_id,
            payload={"enabled": payload.enabled, "interval_seconds": payload.interval_seconds},
        )
        db.commit()
        return {
            "enabled": bool(schedule.enabled),
            "interval_seconds": schedule.interval_seconds,
            "next_due_at": schedule.next_due_at,
        }

    @app.post(
        "/api/v1/datasets/{dataset_id}/uploads",
        status_code=201,
        response_model=UploadResponse,
    )
    async def upload_dataset(
        dataset_id: str,
        file: UploadFile = File(...),
        db: Session = Depends(get_db),
        operator: OperatorSession = Depends(csrf_operator),
        idempotency_key: str = Header(alias="Idempotency-Key"),
    ) -> UploadResponse | JSONResponse:
        dataset = db.get(Dataset, dataset_id)
        if dataset is None:
            raise HTTPException(status_code=404, detail="dataset_not_found")
        suffix = Path(file.filename or "").suffix.casefold()
        source_format = {".csv": "csv", ".json": "json"}.get(suffix)
        if source_format is None:
            raise HTTPException(status_code=415, detail="unsupported_file_format")
        chunks: list[bytes] = []
        total_bytes = 0
        try:
            while chunk := await file.read(64 * 1024):
                total_bytes += len(chunk)
                if total_bytes > app_settings.max_upload_bytes:
                    raise HTTPException(status_code=413, detail="upload_too_large")
                chunks.append(chunk)
        finally:
            await file.close()
        raw = b"".join(chunks)
        try:
            parse_source(raw, source_format)
        except IngestionError as exc:
            raise HTTPException(status_code=422, detail=exc.code.casefold()) from exc
        digest = _hash_bytes(raw)
        request_hash = _json_hash(
            {
                "dataset_id": dataset_id,
                "format": source_format,
                "sha256": digest,
                "bytes": total_bytes,
            }
        )
        route = f"POST:/api/v1/datasets/{dataset_id}/uploads"
        replay = _get_idempotency(
            db,
            actor=operator.actor_id,
            route=route,
            key=idempotency_key,
            request_hash=request_hash,
        )
        if replay is not None:
            db.rollback()
            return replay
        existing = db.scalar(
            select(Upload).where(Upload.dataset_id == dataset_id, Upload.sha256 == digest)
        )
        if existing is not None:
            response_body = {
                "upload_id": existing.id,
                "sha256": existing.sha256,
                "bytes": existing.bytes,
                "format": existing.format,
            }
            _complete_idempotency(
                db,
                actor=operator.actor_id,
                route=route,
                key=idempotency_key,
                response_status=201,
                response_body=response_body,
            )
            _audit(
                db,
                actor=operator.actor_id,
                action="UPLOAD_DEDUPLICATED",
                resource_type="upload",
                resource_id=existing.id,
                correlation_id=existing.id,
                payload={
                    "sha256": digest,
                    "bytes": existing.bytes,
                    "format": existing.format,
                },
            )
            db.commit()
            return UploadResponse.model_validate(response_body)
        storage_root = app_settings.data_root / "inbox-raw" / dataset_id
        relative_path, stored_hash = store_raw_bytes(storage_root, raw, source_format)
        raw_path = (Path("inbox-raw") / dataset_id / relative_path).as_posix()
        if stored_hash != digest:
            db.rollback()
            raise HTTPException(status_code=500, detail="raw_hash_mismatch")
        record = Upload(
            id=str(uuid.uuid4()),
            dataset_id=dataset_id,
            sha256=digest,
            raw_path=raw_path,
            bytes=total_bytes,
            format=source_format,
            created_at=timestamp(),
        )
        db.add(record)
        response_body = {
            "upload_id": record.id,
            "sha256": digest,
            "bytes": total_bytes,
            "format": source_format,
        }
        _complete_idempotency(
            db,
            actor=operator.actor_id,
            route=route,
            key=idempotency_key,
            response_status=201,
            response_body=response_body,
        )
        _audit(
            db,
            actor=operator.actor_id,
            action="UPLOAD_ACCEPTED",
            resource_type="upload",
            resource_id=record.id,
            correlation_id=record.id,
            payload={"sha256": digest, "bytes": total_bytes, "format": source_format},
        )
        db.commit()
        return UploadResponse.model_validate(response_body)

    @app.post("/api/v1/datasets/{dataset_id}/runs", status_code=202, response_model=RunResponse)
    def create_run(
        dataset_id: str,
        payload: RunCreateRequest,
        db: Session = Depends(get_db),
        operator: OperatorSession = Depends(csrf_operator),
        idempotency_key: str = Header(alias="Idempotency-Key"),
    ) -> RunResponse | JSONResponse:
        dataset = db.get(Dataset, dataset_id)
        if dataset is None:
            raise HTTPException(status_code=404, detail="dataset_not_found")
        upload = db.get(Upload, payload.upload_id)
        if upload is None:
            raise HTTPException(status_code=404, detail="upload_not_found")
        if upload.dataset_id != dataset_id:
            raise HTTPException(status_code=409, detail="cross_dataset_upload")
        contract = db.scalar(
            select(Contract).where(
                Contract.dataset_id == dataset_id, Contract.version == payload.contract_version
            )
        )
        if contract is None:
            raise HTTPException(status_code=409, detail="contract_version_unavailable")
        fingerprint = _json_hash(
            {
                "dataset_id": dataset_id,
                "upload_sha256": upload.sha256,
                "contract_hash": contract.contract_hash,
                "pipeline_version": "1",
                "run_revision": payload.run_revision,
            }
        )
        request_hash = _json_hash(payload.model_dump(mode="json") | {"dataset_id": dataset_id})
        route = f"POST:/api/v1/datasets/{dataset_id}/runs"
        replay = _get_idempotency(
            db,
            actor=operator.actor_id,
            route=route,
            key=idempotency_key,
            request_hash=request_hash,
        )
        if replay is not None:
            db.rollback()
            return replay
        existing = db.scalar(select(Run).where(Run.fingerprint == fingerprint))
        if existing is not None:
            response_body = _run_response(existing).model_dump(mode="json")
            _complete_idempotency(
                db,
                actor=operator.actor_id,
                route=route,
                key=idempotency_key,
                response_status=202,
                response_body=response_body,
            )
            db.commit()
            return RunResponse.model_validate(response_body)
        active = db.scalar(
            select(Run.id)
            .where(Run.dataset_id == dataset_id, Run.status.in_(ACTIVE_STATES))
            .limit(1)
        )
        if active is not None:
            db.rollback()
            raise HTTPException(status_code=409, detail="dataset_run_conflict")
        pending_jobs = db.scalar(
            select(func.count()).select_from(Job).where(Job.state.in_(["QUEUED", "RETRY_WAIT"]))
        )
        if (pending_jobs or 0) >= 100:
            db.rollback()
            raise HTTPException(status_code=429, detail="job_queue_full")
        run_id = str(uuid.uuid4())
        created = timestamp()
        run = Run(
            id=run_id,
            dataset_id=dataset_id,
            upload_id=upload.id,
            contract_id=contract.id,
            fingerprint=fingerprint,
            status="QUEUED",
            state_version=0,
            run_revision=payload.run_revision,
            mode="rules",
            created_at=created,
            updated_at=created,
        )
        job = Job(
            id=str(uuid.uuid4()),
            run_id=run_id,
            kind="PROCESS",
            attempt_group=0,
            state="QUEUED",
            attempts=0,
            available_at=created,
        )
        response_body = _run_response(run).model_dump(mode="json")
        db.add(run)
        try:
            db.flush()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(status_code=409, detail="dataset_run_conflict") from exc
        db.add(job)
        _event(db, run_id, "RUN_QUEUED", {"status": "QUEUED"})
        _audit(
            db,
            actor=operator.actor_id,
            action="RUN_ADMITTED",
            resource_type="run",
            resource_id=run_id,
            correlation_id=run_id,
            payload={
                "dataset_id": dataset_id,
                "upload_id": upload.id,
                "run_revision": payload.run_revision,
            },
        )
        _complete_idempotency(
            db,
            actor=operator.actor_id,
            route=route,
            key=idempotency_key,
            response_status=202,
            response_body=response_body,
        )
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(status_code=409, detail="dataset_run_conflict") from exc
        return RunResponse.model_validate(response_body)

    @app.get("/api/v1/runs", response_model=None)
    def list_runs(
        limit: int = 100,
        cursor: str | None = None,
        db: Session = Depends(get_db),
        _operator: OperatorSession = Depends(current_operator),
    ) -> dict[str, Any]:
        if not 1 <= limit <= 100:
            raise HTTPException(status_code=422, detail="invalid_limit")
        after = _decode_cursor(cursor)
        statement = select(Run, Dataset.name).join(Dataset, Dataset.id == Run.dataset_id)
        if after:
            statement = statement.where(Run.id > after)
        rows = list(db.execute(statement.order_by(Run.id).limit(limit + 1)))
        page = rows[:limit]
        return {
            "items": [
                _run_response(run).model_copy(update={"dataset_name": name}).model_dump()
                for run, name in page
            ],
            "next_cursor": _encode_cursor(page[-1][0].id) if len(rows) > limit else None,
        }

    @app.get("/api/v1/runs/{run_id}", response_model=RunResponse)
    def get_run(
        run_id: str,
        db: Session = Depends(get_db),
        _operator: OperatorSession = Depends(current_operator),
    ) -> RunResponse:
        run = db.get(Run, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="run_not_found")
        dataset = db.get(Dataset, run.dataset_id)
        return _run_response(run).model_copy(
            update={"dataset_name": dataset.name if dataset else None}
        )

    @app.post("/api/v1/runs/{run_id}/cancel", response_model=RunResponse)
    def cancel_queued_run(
        run_id: str,
        db: Session = Depends(get_db),
        operator: OperatorSession = Depends(csrf_operator),
        idempotency_key: str = Header(alias="Idempotency-Key"),
    ) -> RunResponse | JSONResponse:
        db.execute(text("BEGIN IMMEDIATE"))
        run = db.get(Run, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="run_not_found")
        route = f"POST:/api/v1/runs/{run_id}/cancel"
        replay = _get_idempotency(
            db,
            actor=operator.actor_id,
            route=route,
            key=idempotency_key,
            request_hash=_json_hash({"run_id": run_id}),
        )
        if replay is not None:
            db.rollback()
            return replay
        if run.status == "FAILED" and run.error_code == "OPERATOR_CANCELLED":
            response = _run_response(run)
        else:
            job = db.scalar(
                select(Job).where(Job.run_id == run_id, Job.state.in_(["QUEUED", "RETRY_WAIT"]))
            )
            if run.status not in {"QUEUED", "RETRY_WAIT"} or job is None:
                raise HTTPException(status_code=409, detail="run_cannot_be_cancelled")
            run.status = "FAILED"
            run.error_code = "OPERATOR_CANCELLED"
            run.state_version += 1
            run.updated_at = run.finished_at = timestamp()
            job.state = "FAILED"
            job.last_error_code = "OPERATOR_CANCELLED"
            job.lease_owner = job.lease_until = job.heartbeat_at = None
            _event(db, run_id, "RUN_CANCELLED", {"status": "FAILED"})
            _audit(
                db,
                actor=operator.actor_id,
                action="RUN_CANCELLED",
                resource_type="run",
                resource_id=run_id,
                correlation_id=run_id,
                payload={"previous_state": "queued"},
            )
            response = _run_response(run)
        _complete_idempotency(
            db,
            actor=operator.actor_id,
            route=route,
            key=idempotency_key,
            response_status=200,
            response_body=response.model_dump(mode="json"),
        )
        db.commit()
        return response

    @app.get("/api/v1/runs/{run_id}/events", response_model=EventListResponse)
    def get_run_events(
        run_id: str,
        cursor: str | None = None,
        limit: int = 100,
        db: Session = Depends(get_db),
        _operator: OperatorSession = Depends(current_operator),
    ) -> EventListResponse:
        if db.get(Run, run_id) is None:
            raise HTTPException(status_code=404, detail="run_not_found")
        if not 1 <= limit <= 200:
            raise HTTPException(status_code=422, detail="invalid_limit")
        after_seq = _decode_cursor(cursor)
        try:
            sequence = int(after_seq) if after_seq else 0
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="invalid_cursor") from exc
        events = list(
            db.scalars(
                select(RunEvent)
                .where(RunEvent.run_id == run_id, RunEvent.seq > sequence)
                .order_by(RunEvent.seq)
                .limit(limit + 1)
            )
        )
        has_more = len(events) > limit
        events = events[:limit]
        return EventListResponse(
            items=[
                EventResponse(
                    event_id=event.id,
                    run_id=run_id,
                    seq=event.seq,
                    event_type=event.event_type,
                    payload=json.loads(event.payload_json),
                    occurred_at=event.occurred_at,
                )
                for event in events
            ],
            next_cursor=_encode_cursor(str(events[-1].seq)) if has_more and events else None,
        )

    @contextmanager
    def lakehouse_reader():
        with closing(sqlite3.connect(app_settings.database_path)) as connection:
            publisher = IcebergPublisher(
                LocalSqlCatalogConfig(
                    catalog_name=catalog_name_for_root(app_settings.data_root),
                    catalog_database=app_settings.data_root / "catalog" / "catalog.sqlite",
                    warehouse=app_settings.data_root / "warehouse",
                ),
                SqlitePublicationIntentRepository(connection),
            )
            yield publisher

    def dataset_table(db: Session, dataset_id: str) -> str:
        if db.get(Dataset, dataset_id) is None:
            raise HTTPException(status_code=404, detail="dataset_not_found")
        return table_identifier_for_dataset(
            dataset_id, catalog_name_for_root(app_settings.data_root)
        )

    @app.get("/api/v1/datasets/{dataset_id}/gold")
    def gold_history(
        dataset_id: str,
        db: Session = Depends(get_db),
        _operator: OperatorSession = Depends(current_operator),
    ) -> dict[str, Any]:
        dataset_table(db, dataset_id)
        table_id = table_identifier_for_dataset(
            dataset_id, catalog_name_for_root(app_settings.data_root), "gold"
        )
        with lakehouse_reader() as publisher:
            try:
                history = publisher.snapshot_history(table_id)
            except KeyError:
                history = ()
            versions = []
            for snapshot in reversed(history):
                if snapshot["row_count"] != 1:
                    continue
                row = publisher.scan_snapshot(table_id, snapshot["snapshot_id"]).to_pylist()[0]
                versions.append(
                    {
                        "snapshot_id": snapshot["snapshot_id"],
                        "is_current": snapshot["is_current"],
                        "operation_id": snapshot["operation_id"],
                        "source_silver_snapshot_id": row["source_silver_snapshot_id"],
                        "source_candidate_hash": row["source_candidate_hash"],
                        "order_count": row["order_count"],
                        "total_amount": str(row["total_amount"]),
                    }
                )
        return {"table_identifier": table_id, "items": versions}

    @app.get("/api/v1/datasets/{dataset_id}/snapshots")
    def list_snapshots(
        dataset_id: str,
        limit: int = 100,
        cursor: str | None = None,
        db: Session = Depends(get_db),
        _operator: OperatorSession = Depends(current_operator),
    ) -> dict[str, Any]:
        if not 1 <= limit <= 100:
            raise HTTPException(status_code=422, detail="invalid_limit")
        table_id = dataset_table(db, dataset_id)
        with lakehouse_reader() as publisher:
            try:
                history = list(publisher.snapshot_history(table_id))
            except KeyError:
                history = []
        history.reverse()
        after = _decode_cursor(cursor)
        if after:
            positions = [
                index for index, item in enumerate(history) if item["snapshot_id"] == after
            ]
            if not positions:
                raise HTTPException(status_code=422, detail="invalid_cursor")
            history = history[positions[0] + 1 :]
        page = history[:limit]
        return {
            "items": [
                item
                | {
                    "committed_at": datetime.fromtimestamp(
                        item["committed_at_ms"] / 1000, UTC
                    ).isoformat()
                }
                for item in page
            ],
            "next_cursor": _encode_cursor(page[-1]["snapshot_id"])
            if len(history) > limit
            else None,
        }

    @app.get("/api/v1/datasets/{dataset_id}/compare")
    def compare_snapshots(
        dataset_id: str,
        from_snapshot: str,
        to_snapshot: str,
        db: Session = Depends(get_db),
        _operator: OperatorSession = Depends(current_operator),
    ) -> dict[str, Any]:
        table_id = dataset_table(db, dataset_id)
        with lakehouse_reader() as publisher:
            try:
                before = publisher.scan_snapshot(table_id, from_snapshot).num_rows
                after = publisher.scan_snapshot(table_id, to_snapshot).num_rows
            except KeyError as exc:
                raise HTTPException(status_code=404, detail="snapshot_not_found") from exc
        return {
            "from_rows": before,
            "to_rows": after,
            "delta": after - before,
            "comparison_mode": "row_count",
        }

    @app.get("/api/v1/datasets/{dataset_id}/export")
    def export_snapshot(
        dataset_id: str,
        snapshot_id: str,
        db: Session = Depends(get_db),
        _operator: OperatorSession = Depends(current_operator),
    ) -> HttpResponse:
        table_id = dataset_table(db, dataset_id)
        with lakehouse_reader() as publisher:
            try:
                table = publisher.scan_snapshot(table_id, snapshot_id)
            except KeyError as exc:
                raise HTTPException(status_code=404, detail="snapshot_not_found") from exc
        dataset = db.get(Dataset, dataset_id)
        contract = db.scalar(
            select(Contract).where(
                Contract.dataset_id == dataset_id,
                Contract.version == dataset.active_contract_version,
            )
        )
        if contract is None:
            raise HTTPException(status_code=503, detail="active_contract_missing")
        from veriforge.domain.contracts import DatasetContract

        content = candidate_csv_bytes(
            DatasetContract.model_validate_json(contract.body_json), tuple(table.to_pylist())
        )
        _audit(
            db,
            actor=_operator.actor_id,
            action="SNAPSHOT_EXPORT",
            resource_type="dataset",
            resource_id=dataset_id,
            correlation_id=dataset_id,
            payload={"snapshot_id": snapshot_id},
        )
        db.commit()
        filename = f"veriforge-{dataset_id}-{snapshot_id}.csv"
        return HttpResponse(
            content=content,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @app.get("/api/v1/runs/{run_id}/report")
    def get_run_report(
        run_id: str,
        db: Session = Depends(get_db),
        _operator: OperatorSession = Depends(current_operator),
    ) -> dict[str, Any]:
        run = db.get(Run, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="run_not_found")
        if not run.report_json:
            raise HTTPException(status_code=409, detail="report_not_available")
        bundle = json.loads(run.report_json)
        report = bundle.get("report", {})
        manifest = bundle.get("manifest", {})
        publication = db.scalar(select(Publication).where(Publication.run_id == run_id))
        quality_fields = (
            "input_sha256",
            "schema_hash",
            "candidate_hash",
            "source_format",
            "missing_cells_before_dedupe",
            "missing_rows_before_dedupe",
            "missing_cells_after_dedupe",
            "missing_rows_after_dedupe",
            "field_missing_counts",
            "violations",
        )
        return {
            "run_id": run.id,
            "dataset_id": run.dataset_id,
            "status": run.status,
            "counts": json.loads(run.counts_json or "{}"),
            "quality": {field: report.get(field) for field in quality_fields},
            "verification": {
                "status": "VERIFIED" if manifest.get("verification") else "PENDING",
                "snapshot_id": publication.snapshot_id if publication else None,
                "evidence": manifest.get("verification"),
            },
            "agents": manifest.get("agent_workflow"),
        }

    @app.get("/api/v1/audit")
    def list_audit(
        limit: int = 100,
        cursor: str | None = None,
        db: Session = Depends(get_db),
        _operator: OperatorSession = Depends(current_operator),
    ) -> dict[str, Any]:
        if not 1 <= limit <= 100:
            raise HTTPException(status_code=422, detail="invalid_limit")
        after = _decode_cursor(cursor)
        statement = select(AuditEvent).order_by(AuditEvent.id)
        if after:
            statement = statement.where(AuditEvent.id > after)
        rows = list(db.scalars(statement.limit(limit + 1)))
        page = rows[:limit]
        return {
            "items": [
                {
                    "id": row.id,
                    "actor_id": row.actor_id,
                    "action": row.action,
                    "resource_type": row.resource_type,
                    "resource_id": row.resource_id,
                    "correlation_id": row.correlation_id,
                    "result": row.result,
                    "payload": json.loads(row.payload_json),
                    "occurred_at": row.occurred_at,
                }
                for row in page
            ],
            "next_cursor": _encode_cursor(page[-1].id) if len(rows) > limit else None,
        }

    @app.get("/api/v1/approvals", response_model=ApprovalListResponse)
    def list_approvals(
        status: str = "PENDING",
        limit: int = 100,
        cursor: str | None = None,
        db: Session = Depends(get_db),
        _operator: OperatorSession = Depends(current_operator),
    ) -> ApprovalListResponse:
        if not 1 <= limit <= 100:
            raise HTTPException(status_code=422, detail="invalid_limit")
        normalized_status = status.upper()
        if normalized_status not in {"PENDING", "APPROVED", "REJECTED", "SUPERSEDED", "EXPIRED"}:
            raise HTTPException(status_code=422, detail="invalid_approval_status")
        after_id = _decode_cursor(cursor)
        statement = (
            select(Proposal, Run, Dataset)
            .join(Run, Run.id == Proposal.run_id)
            .join(Dataset, Dataset.id == Run.dataset_id)
            .where(Proposal.status == normalized_status)
            .order_by(Proposal.id)
            .limit(limit + 1)
        )
        if after_id:
            statement = statement.where(Proposal.id > after_id)
        rows = list(db.execute(statement))
        has_more = len(rows) > limit
        rows = rows[:limit]
        items: list[ApprovalProposalResponse] = []
        for proposal, run, dataset in rows:
            simulation = json.loads(proposal.simulation_json)
            operations = json.loads(proposal.operations_json)
            affected = int(simulation.get("pending_review_rows", 0))
            items.append(
                ApprovalProposalResponse(
                    approval_id=proposal.id,
                    proposal_id=proposal.id,
                    run_id=run.id,
                    dataset_name=dataset.name,
                    revision=proposal.revision,
                    proposal_hash=proposal.proposal_hash,
                    status=proposal.status,
                    rationale=(
                        f"{affected} row(s) require review before publication. "
                        "Only rule-linked quarantine operations are currently allowed."
                    ),
                    operations=operations,
                    preview=ApprovalPreview(
                        affected_rows=affected,
                        before_rows=int(simulation.get("raw_rows", 0)),
                        after_rows=int(simulation.get("candidate_rows", 0)),
                    ),
                    expires_at=proposal.expires_at,
                )
            )
        return ApprovalListResponse(
            items=items,
            next_cursor=_encode_cursor(rows[-1][0].id) if has_more and rows else None,
        )

    @app.post(
        "/api/v1/approvals/{approval_id}/decision",
        status_code=202,
        response_model=ApprovalDecisionResponse,
    )
    def decide_approval(
        approval_id: str,
        payload: ApprovalDecisionRequest,
        db: Session = Depends(get_db),
        operator: OperatorSession = Depends(csrf_operator),
        idempotency_key: str = Header(alias="Idempotency-Key"),
    ) -> ApprovalDecisionResponse | JSONResponse:
        db.execute(text("BEGIN IMMEDIATE"))
        request_body = payload.model_dump(mode="json", exclude_none=True)
        request_hash = _json_hash({"proposal_id": approval_id, **request_body})
        route = f"POST:/api/v1/approvals/{approval_id}/decision"
        replay = _get_idempotency(
            db,
            actor=operator.actor_id,
            route=route,
            key=idempotency_key,
            request_hash=request_hash,
        )
        if replay is not None:
            db.rollback()
            return replay

        proposal = db.get(Proposal, approval_id)
        if proposal is None:
            raise HTTPException(status_code=404, detail="proposal_not_found")
        normalized_hash = payload.proposal_hash.removeprefix("sha256:")
        if proposal.revision != payload.revision or not hmac.compare_digest(
            proposal.proposal_hash, normalized_hash
        ):
            raise HTTPException(status_code=409, detail="proposal_revision_stale")
        if proposal.status != "PENDING":
            raise HTTPException(status_code=409, detail="proposal_already_decided")
        run = db.get(Run, proposal.run_id)
        if run is None or run.status != "WAITING_APPROVAL":
            raise HTTPException(status_code=409, detail="run_not_waiting_for_approval")
        upload = db.get(Upload, run.upload_id)
        contract = db.get(Contract, run.contract_id)
        if (
            upload is None
            or contract is None
            or upload.sha256 != proposal.input_hash
            or contract.contract_hash != proposal.contract_hash
            or run.candidate_hash != proposal.candidate_hash
        ):
            raise HTTPException(status_code=409, detail="proposal_binding_stale")

        now = utc_now()
        if parse_timestamp(proposal.expires_at) <= now:
            proposal.status = "EXPIRED"
            run.status = "REJECTED"
            run.state_version += 1
            run.updated_at = timestamp(now)
            run.finished_at = run.updated_at
            expired_approval = Approval(
                id=str(uuid.uuid4()),
                proposal_id=proposal.id,
                actor_id=operator.actor_id,
                decision="EXPIRE",
                reason="Approval proposal expired before a decision was accepted.",
                proposal_hash=proposal.proposal_hash,
                decided_at=run.updated_at,
            )
            db.add(expired_approval)
            _event(db, run.id, "APPROVAL_EXPIRED", {"proposal_id": proposal.id})
            _event(db, run.id, "RUN_REJECTED", {"reason": "proposal_expired"})
            _audit(
                db,
                actor=operator.actor_id,
                action="APPROVAL_EXPIRED",
                resource_type="proposal",
                resource_id=proposal.id,
                correlation_id=run.id,
                payload={"revision": proposal.revision},
                result="EXPIRED",
            )
            expired_body = {"detail": "proposal_expired"}
            _complete_idempotency(
                db,
                actor=operator.actor_id,
                route=route,
                key=idempotency_key,
                response_status=409,
                response_body=expired_body,
            )
            db.commit()
            return JSONResponse(status_code=409, content=expired_body)

        stored_operations = json.loads(proposal.operations_json)
        simulation = json.loads(proposal.simulation_json)
        pending_ordinals = {int(value) for value in simulation.get("pending_ordinals", [])}
        report_body = json.loads(run.report_json or "{}").get("report", {})
        allowed_by_rule: dict[str, set[int]] = {}
        for violation in report_body.get("violations", []):
            allowed_by_rule.setdefault(violation["rule_id"], set()).add(int(violation["ordinal"]))

        operations = stored_operations
        if payload.decision == "edit":
            if payload.operations is None:
                raise HTTPException(status_code=422, detail="edited_operations_required")
            operations = [
                item.model_dump(mode="json", exclude_none=True) for item in payload.operations
            ]
        seen_ordinals: set[int] = set()
        for operation in operations:
            if (
                operation.get("type") != "quarantine_by_rule"
                or not operation.get("rule_id")
                or operation.get("column") is not None
                or operation.get("parameters") is not None
            ):
                raise HTTPException(status_code=422, detail="operation_not_allowlisted")
            ordinals = operation.get("row_ordinals")
            if not isinstance(ordinals, list) or not ordinals:
                raise HTTPException(status_code=422, detail="operation_ordinals_required")
            normalized_ordinals = {int(value) for value in ordinals}
            if len(normalized_ordinals) != len(ordinals) or normalized_ordinals & seen_ordinals:
                raise HTTPException(status_code=422, detail="operation_ordinals_duplicate")
            if not normalized_ordinals <= allowed_by_rule.get(operation["rule_id"], set()):
                raise HTTPException(status_code=422, detail="operation_rule_mismatch")
            seen_ordinals.update(normalized_ordinals)
        if not seen_ordinals <= pending_ordinals:
            raise HTTPException(status_code=422, detail="operation_row_not_pending")
        if payload.decision == "approve" and seen_ordinals != pending_ordinals:
            raise HTTPException(status_code=409, detail="approval_does_not_cover_pending_rows")

        decided_at = timestamp(now)
        approval = Approval(
            id=str(uuid.uuid4()),
            proposal_id=proposal.id,
            actor_id=operator.actor_id,
            decision=payload.decision.upper(),
            reason=payload.reason.strip(),
            proposal_hash=proposal.proposal_hash,
            decided_at=decided_at,
        )
        db.add(approval)
        if payload.decision == "edit":
            proposal.status = "SUPERSEDED"
            revised_operations_json = json.dumps(
                operations, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            )
            revision = proposal.revision + 1
            revised_hash = _json_hash(
                {
                    "run_id": run.id,
                    "revision": revision,
                    "input_hash": proposal.input_hash,
                    "candidate_hash": proposal.candidate_hash,
                    "contract_hash": proposal.contract_hash,
                    "operations": operations,
                    "simulation": simulation,
                }
            )
            revised = Proposal(
                id=str(uuid.uuid4()),
                run_id=run.id,
                revision=revision,
                operations_json=revised_operations_json,
                input_hash=proposal.input_hash,
                candidate_hash=proposal.candidate_hash,
                contract_hash=proposal.contract_hash,
                proposal_hash=revised_hash,
                simulation_json=json.dumps(
                    simulation, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                ),
                status="PENDING",
                expires_at=timestamp(now + timedelta(hours=24)),
                created_at=decided_at,
            )
            db.add(revised)
            result_status = "PENDING"
            result_approval_id = revised.id
            _event(
                db,
                run.id,
                "PROPOSAL_REVISED",
                {
                    "previous_proposal_id": proposal.id,
                    "proposal_id": revised.id,
                    "revision": revision,
                },
            )
        elif payload.decision == "reject":
            proposal.status = "REJECTED"
            run.status = "REJECTED"
            run.state_version += 1
            run.updated_at = decided_at
            run.finished_at = decided_at
            result_status = "REJECTED"
            result_approval_id = approval.id
            _event(db, run.id, "APPROVAL_REJECTED", {"proposal_id": proposal.id})
            _event(db, run.id, "RUN_REJECTED", {"reason": "operator_rejected"})
        else:
            proposal.status = "APPROVED"
            run.status = "QUEUED"
            run.state_version += 1
            run.updated_at = decided_at
            resume = ResumeIntent(
                id=str(uuid.uuid4()),
                run_id=run.id,
                approval_id=approval.id,
                state="PENDING",
                created_at=decided_at,
            )
            job = Job(
                id=str(uuid.uuid4()),
                run_id=run.id,
                kind="APPROVAL_RESUME",
                attempt_group=proposal.revision,
                state="QUEUED",
                attempts=0,
                available_at=decided_at,
            )
            db.add_all([resume, job])
            result_status = "APPROVED"
            result_approval_id = approval.id
            _event(db, run.id, "APPROVAL_ACCEPTED", {"proposal_id": proposal.id})
            _event(db, run.id, "RUN_QUEUED", {"status": "QUEUED", "reason": "approval_resume"})

        _audit(
            db,
            actor=operator.actor_id,
            action=f"APPROVAL_{payload.decision.upper()}",
            resource_type="proposal",
            resource_id=proposal.id,
            correlation_id=run.id,
            payload={"revision": proposal.revision, "proposal_hash": proposal.proposal_hash},
            result="ACCEPTED",
        )
        response_body = {"approval_id": result_approval_id, "status": result_status}
        _complete_idempotency(
            db,
            actor=operator.actor_id,
            route=route,
            key=idempotency_key,
            response_status=202,
            response_body=response_body,
        )
        db.commit()
        return ApprovalDecisionResponse.model_validate(response_body)

    return app


app = create_app()
