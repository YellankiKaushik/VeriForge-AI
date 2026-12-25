from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    data_root: Path
    max_upload_bytes: int = 25 * 1024 * 1024
    max_rows: int = 100_000
    max_columns: int = 200
    bind_host: str = "127.0.0.1"
    api_port: int = 8000
    allowed_origin: str = "http://127.0.0.1:3000"
    cookie_name: str = "lakeguard_session"
    session_absolute_seconds: int = 8 * 60 * 60
    session_idle_seconds: int = 30 * 60
    agent_provider: str = "rules"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = ""
    local_api_url: str = "http://127.0.0.1:8080/v1"
    local_api_model: str = ""
    agent_timeout_seconds: int = 30
    watched_folders: tuple[tuple[str, Path], ...] = ()

    @property
    def database_path(self) -> Path:
        return self.data_root / "operational.sqlite"

    @property
    def bootstrap_secret_path(self) -> Path:
        return self.data_root / "bootstrap.secret"

    @property
    def agent_checkpoint_path(self) -> Path:
        return self.data_root / "checkpoints" / "agents.sqlite"

    @classmethod
    def from_env(cls) -> Settings:
        configured_root = os.environ.get("LAKEGUARD_DATA_DIR", "var")
        root = Path(configured_root).expanduser()
        if not root.is_absolute():
            root = REPOSITORY_ROOT / root
        host = os.environ.get("LAKEGUARD_BIND_HOST", "127.0.0.1")
        provider = os.environ.get(
            "LAKEGUARD_AGENT_PROVIDER", os.environ.get("LAKEGUARD_PROVIDER", "rules")
        ).casefold()
        if provider not in {"rules", "ollama", "local-api"}:
            raise ValueError("LAKEGUARD_AGENT_PROVIDER must be rules, ollama, or local-api")
        timeout = int(os.environ.get("LAKEGUARD_AGENT_TIMEOUT_SECONDS", "30"))
        if not 1 <= timeout <= 60:
            raise ValueError("LAKEGUARD_AGENT_TIMEOUT_SECONDS must be between 1 and 60")
        if host not in {"127.0.0.1", "::1", "localhost"}:
            raise ValueError("VeriForge AI may only bind to a loopback address")
        folder_config = json.loads(os.environ.get("LAKEGUARD_WATCHED_FOLDERS", "{}"))
        if not isinstance(folder_config, dict) or not all(
            isinstance(key, str) and isinstance(value, str) for key, value in folder_config.items()
        ):
            raise ValueError("LAKEGUARD_WATCHED_FOLDERS must map dataset IDs to local paths")
        folders = tuple((key, Path(value).expanduser()) for key, value in folder_config.items())
        if any(not path.is_absolute() for _, path in folders):
            raise ValueError("watched folder paths must be absolute")
        return cls(
            data_root=root.resolve(),
            max_upload_bytes=int(os.environ.get("LAKEGUARD_MAX_UPLOAD_BYTES", 25 * 1024 * 1024)),
            bind_host=host,
            api_port=int(os.environ.get("LAKEGUARD_API_PORT", "8000")),
            allowed_origin=os.environ.get("LAKEGUARD_ALLOWED_ORIGIN", "http://127.0.0.1:3000"),
            agent_provider=provider,
            ollama_base_url=os.environ.get("LAKEGUARD_OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
            ollama_model=os.environ.get("LAKEGUARD_OLLAMA_MODEL", ""),
            local_api_url=os.environ.get("LAKEGUARD_LOCAL_API_URL", "http://127.0.0.1:8080/v1"),
            local_api_model=os.environ.get("LAKEGUARD_LOCAL_API_MODEL", ""),
            agent_timeout_seconds=timeout,
            watched_folders=folders,
        )
