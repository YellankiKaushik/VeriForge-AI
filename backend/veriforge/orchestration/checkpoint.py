from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import aiosqlite

os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", "true")

from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from veriforge.agents.schemas import (
    AgentContext,
    AgentProvenance,
    AgentReport,
    CastColumn,
    Diagnosis,
    DropExactDuplicates,
    NormalizeWhitespace,
    QuarantineByRule,
    RemediationProposal,
)


def checkpoint_serializer() -> JsonPlusSerializer:
    """Allow only the application's typed workflow records in checkpoint payloads."""
    records = (
        AgentContext,
        AgentProvenance,
        AgentReport,
        CastColumn,
        Diagnosis,
        DropExactDuplicates,
        NormalizeWhitespace,
        QuarantineByRule,
        RemediationProposal,
    )
    current = [(record.__module__, record.__name__) for record in records]
    legacy = [("lakeguard.agents.schemas", record.__name__) for record in records]
    return JsonPlusSerializer(allowed_msgpack_modules=[*current, *legacy])


class SqliteGraphCheckpoint:
    """SQLite continuation store, separate from the authoritative operational database."""

    def __init__(self, path: Path) -> None:
        requested = path.expanduser().absolute()
        if requested.is_symlink():
            raise ValueError("checkpoint database cannot be a symlink")
        resolved = requested.resolve()
        resolved.parent.mkdir(parents=True, exist_ok=True)
        self.path = resolved
        self.connection = sqlite3.connect(resolved, check_same_thread=False, timeout=5)
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA synchronous=FULL")
        self.connection.execute("PRAGMA foreign_keys=ON")
        self.connection.execute("PRAGMA busy_timeout=5000")
        self.saver = SqliteSaver(self.connection, serde=checkpoint_serializer())
        self.saver.setup()

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> SqliteGraphCheckpoint:
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()


class AsyncSqliteGraphCheckpoint:
    """Async SQLite saver for async LangGraph runs and concurrent worker slots."""

    def __init__(self, path: Path) -> None:
        requested = path.expanduser().absolute()
        if requested.is_symlink():
            raise ValueError("checkpoint database cannot be a symlink")
        self.path = requested.resolve()
        self.connection: aiosqlite.Connection | None = None
        self.saver: AsyncSqliteSaver | None = None

    async def __aenter__(self) -> AsyncSqliteGraphCheckpoint:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = await aiosqlite.connect(self.path, timeout=5)
        await self.connection.execute("PRAGMA journal_mode=WAL")
        await self.connection.execute("PRAGMA synchronous=FULL")
        await self.connection.execute("PRAGMA foreign_keys=ON")
        await self.connection.execute("PRAGMA busy_timeout=5000")
        await self.connection.commit()
        self.saver = AsyncSqliteSaver(self.connection, serde=checkpoint_serializer())
        await self.saver.setup()
        return self

    async def __aexit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if self.connection is not None:
            await self.connection.close()
