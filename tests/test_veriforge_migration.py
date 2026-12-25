from pathlib import Path
from uuid import uuid4

import pytest
from veriforge.agents.schemas import AgentContext
from veriforge.config import Settings, get_setting
from veriforge.lakehouse.catalog import (
    LocalSqlCatalogConfig,
    catalog_name_for_root,
    dispose_catalog,
    open_local_sql_catalog,
)
from veriforge.lakehouse.publisher import RecoveryRequiredError, snapshot_property
from veriforge.orchestration.checkpoint import checkpoint_serializer
from veriforge.workspace import claim_workspace


def test_setting_precedence_and_sensitive_legacy_rejection(monkeypatch, tmp_path):
    monkeypatch.setenv("LAKEGUARD_AGENT_PROVIDER", "ollama")
    monkeypatch.delenv("VERIFORGE_AGENT_PROVIDER", raising=False)
    with pytest.warns(FutureWarning):
        assert get_setting("VERIFORGE_AGENT_PROVIDER") == "ollama"
    monkeypatch.setenv("VERIFORGE_AGENT_PROVIDER", "rules")
    assert get_setting("VERIFORGE_AGENT_PROVIDER") == "rules"
    monkeypatch.delenv("VERIFORGE_DATA_DIR", raising=False)
    monkeypatch.setenv("LAKEGUARD_DATA_DIR", str(tmp_path))
    with pytest.raises(ValueError, match="legacy"):
        Settings.from_env()
    monkeypatch.setenv("LAKEGUARD_BOOTSTRAP_SECRET", "synthetic")
    with pytest.raises(ValueError, match="legacy"):
        get_setting("VERIFORGE_BOOTSTRAP_SECRET")


def test_legacy_checkpoint_record_is_readable(monkeypatch):
    serializer = checkpoint_serializer()
    context = AgentContext(run_id=uuid4())
    with monkeypatch.context() as patch:
        patch.setattr(AgentContext, "__module__", "lakeguard.agents.schemas")
        payload = serializer.dumps_typed(context)
    assert serializer.loads_typed(payload) == context


def test_catalog_identity_and_snapshot_metadata_are_compatible(tmp_path: Path):
    assert catalog_name_for_root(tmp_path) == "veriforge"
    path = tmp_path / "catalog" / "catalog.sqlite"
    catalog = open_local_sql_catalog(
        LocalSqlCatalogConfig("lakeguard", path, tmp_path / "warehouse")
    )
    try:
        catalog.create_namespace("lakeguard")
    finally:
        dispose_catalog(catalog)
    assert catalog_name_for_root(tmp_path) == "lakeguard"
    other = open_local_sql_catalog(
        LocalSqlCatalogConfig("veriforge", path, tmp_path / "warehouse")
    )
    try:
        other.create_namespace("veriforge")
    finally:
        dispose_catalog(other)
    with pytest.raises(ValueError, match="ambiguous"):
        catalog_name_for_root(tmp_path)
    assert snapshot_property({"lakeguard.operation_id": "old"}, "operation_id") == "old"
    assert snapshot_property({"veriforge.operation_id": "new"}, "operation_id") == "new"
    with pytest.raises(RecoveryRequiredError):
        snapshot_property(
            {"lakeguard.operation_id": "a", "veriforge.operation_id": "b"},
            "operation_id",
        )


def test_workspace_rejects_other_or_unmarked_state(tmp_path: Path):
    root = tmp_path / "workspace"
    root.mkdir()
    claim_workspace(root, root / "var")
    claim_workspace(root, root / "var")
    with pytest.raises(ValueError, match="this workspace"):
        claim_workspace(root, tmp_path / "other")
    other = tmp_path / "other"
    (other / "var").mkdir(parents=True)
    (other / "var" / "existing").write_text("synthetic", encoding="utf-8")
    with pytest.raises(ValueError, match="no workspace marker"):
        claim_workspace(other, other / "var")
