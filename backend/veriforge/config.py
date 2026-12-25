from __future__ import annotations

import json
import os
import warnings
from dataclasses import dataclass
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def get_setting(name: str, default: str | int = "") -> str:
    """Prefer the current setting and temporarily read legacy non-secret configuration."""
    if name in os.environ:
        return os.environ[name]
    legacy = name.replace("VERIFORGE_", "LAKEGUARD_", 1)
    if legacy in os.environ:
        if name in {"VERIFORGE_BOOTSTRAP_SECRET", "VERIFORGE_DATA_DIR"}:
            raise ValueError(f"Remove the legacy {legacy} setting and configure {name} explicitly.")
        warnings.warn(
            f"{legacy} is deprecated; configure {name} instead.", FutureWarning, stacklevel=2
        )
        return os.environ[legacy]
    return str(default)


@dataclass(frozen=True)
class Settings:
    data_root: Path
    max_upload_bytes: int = 25 * 1024 * 1024
    max_rows: int = 100_000
    max_columns: int = 200
    bind_host: str = "127.0.0.1"
    api_port: int = 8000
    allowed_origin: str = "http://127.0.0.1:3000"
    cookie_name: str = "veriforge_session"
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
        configured_root = get_setting("VERIFORGE_DATA_DIR", "var")
        root = Path(configured_root).expanduser()
        if not root.is_absolute():
            root = REPOSITORY_ROOT / root
        host = get_setting("VERIFORGE_BIND_HOST", "127.0.0.1")
        provider = get_setting(
            "VERIFORGE_AGENT_PROVIDER", get_setting("VERIFORGE_PROVIDER", "rules")
        ).casefold()
        if provider not in {"rules", "ollama", "local-api"}:
            raise ValueError("VERIFORGE_AGENT_PROVIDER must be rules, ollama, or local-api")
        timeout = int(get_setting("VERIFORGE_AGENT_TIMEOUT_SECONDS", "30"))
        if not 1 <= timeout <= 60:
            raise ValueError("VERIFORGE_AGENT_TIMEOUT_SECONDS must be between 1 and 60")
        if host not in {"127.0.0.1", "::1", "localhost"}:
            raise ValueError("VeriForge AI may only bind to a loopback address")
        folder_config = json.loads(get_setting("VERIFORGE_WATCHED_FOLDERS", "{}"))
        if not isinstance(folder_config, dict) or not all(
            isinstance(key, str) and isinstance(value, str) for key, value in folder_config.items()
        ):
            raise ValueError("VERIFORGE_WATCHED_FOLDERS must map dataset IDs to local paths")
        folders = tuple((key, Path(value).expanduser()) for key, value in folder_config.items())
        if any(not path.is_absolute() for _, path in folders):
            raise ValueError("watched folder paths must be absolute")
        return cls(
            data_root=root.resolve(),
            max_upload_bytes=int(get_setting("VERIFORGE_MAX_UPLOAD_BYTES", 25 * 1024 * 1024)),
            bind_host=host,
            api_port=int(get_setting("VERIFORGE_API_PORT", "8000")),
            allowed_origin=get_setting("VERIFORGE_ALLOWED_ORIGIN", "http://127.0.0.1:3000"),
            agent_provider=provider,
            ollama_base_url=get_setting("VERIFORGE_OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
            ollama_model=get_setting("VERIFORGE_OLLAMA_MODEL", ""),
            local_api_url=get_setting("VERIFORGE_LOCAL_API_URL", "http://127.0.0.1:8080/v1"),
            local_api_model=get_setting("VERIFORGE_LOCAL_API_MODEL", ""),
            agent_timeout_seconds=timeout,
            watched_folders=folders,
        )
