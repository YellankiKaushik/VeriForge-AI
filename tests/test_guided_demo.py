import hashlib

import pytest
from veriforge.guided_demo import FIXTURES, LocalClient


def test_guided_queue_reuses_legacy_line_endings(monkeypatch):
    raw = (FIXTURES / "sales_v1.csv").read_bytes().replace(b"\r\n", b"\n")
    legacy_hash = hashlib.sha256(raw.replace(b"\n", b"\r\n")).hexdigest()
    client = LocalClient.__new__(LocalClient)

    def request(path, *args, **kwargs):
        if path.startswith("/api/v1/runs?"):
            return {
                "items": [{"dataset_id": "synthetic", "run_id": "first"}],
                "next_cursor": None,
            }, {}
        return {"quality": {"input_sha256": legacy_hash}}, {}

    monkeypatch.setattr(client, "request", request)
    monkeypatch.setattr(
        client, "upload", lambda *args: pytest.fail("Unexpected duplicate upload")
    )
    assert client.queue("synthetic", 1) == "first"


def test_guided_queue_rejects_ambiguous_existing_runs(monkeypatch):
    raw = (FIXTURES / "sales_v1.csv").read_bytes().replace(b"\r\n", b"\n")
    digest = hashlib.sha256(raw).hexdigest()
    client = LocalClient.__new__(LocalClient)

    def request(path, *args, **kwargs):
        if path.startswith("/api/v1/runs?"):
            return {
                "items": [
                    {"dataset_id": "synthetic", "run_id": "first"},
                    {"dataset_id": "synthetic", "run_id": "second"},
                ],
                "next_cursor": None,
            }, {}
        return {"quality": {"input_sha256": digest}}, {}

    monkeypatch.setattr(client, "request", request)
    with pytest.raises(RuntimeError, match="Multiple matching"):
        client.queue("synthetic", 1)
