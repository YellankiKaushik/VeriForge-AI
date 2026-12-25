from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import HTTPException, Request, status

from lakeguard.config import Settings
from lakeguard.persistence.models import OperatorSession


def utc_now() -> datetime:
    return datetime.now(UTC)


def timestamp(value: datetime | None = None) -> str:
    return (value or utc_now()).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def read_bootstrap_secret(settings: Settings) -> str:
    configured = os.environ.get("LAKEGUARD_BOOTSTRAP_SECRET")
    if configured:
        return configured
    secret_path: Path = settings.bootstrap_secret_path
    try:
        return secret_path.read_text(encoding="utf-8")
    except OSError:
        return ""


def verify_origin(request: Request, allowed_origin: str) -> None:
    if request.headers.get("origin") != allowed_origin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="origin_rejected")


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, maximum: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        events = self._events[key]
        while events and now - events[0] >= window_seconds:
            events.popleft()
        if len(events) >= maximum:
            raise HTTPException(status_code=429, detail="rate_limited")
        events.append(now)


def new_session(settings: Settings) -> tuple[str, str, OperatorSession]:
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(24)
    created = utc_now()
    expires = created + timedelta(seconds=settings.session_absolute_seconds)
    record = OperatorSession(
        id_hash=sha256_text(token),
        actor_id="local-operator",
        csrf_hash=sha256_text(csrf),
        created_at=timestamp(created),
        expires_at=timestamp(expires),
        last_seen_at=timestamp(created),
        revoked_at=None,
    )
    return token, csrf, record


def validate_csrf(record: OperatorSession, submitted: str | None) -> None:
    if not submitted or not hmac.compare_digest(record.csrf_hash, sha256_text(submitted)):
        raise HTTPException(status_code=403, detail="csrf_rejected")
