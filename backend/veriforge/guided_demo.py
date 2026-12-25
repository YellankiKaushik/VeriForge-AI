"""Opt in to synthetic sales in the running local workspace, with manual approval."""

from __future__ import annotations

import argparse
import hashlib
import http.cookiejar
import json
import time
import urllib.error
import urllib.request
import uuid
from contextlib import suppress

from veriforge.config import REPOSITORY_ROOT

API = "http://127.0.0.1:8000"
ORIGIN = "http://127.0.0.1:3000"
FIXTURES = REPOSITORY_ROOT / "tests" / "fixtures"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class LocalClient:
    def __init__(self, secret: str) -> None:
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
            NoRedirect(),
        )
        self.csrf = ""
        _, headers = self.request("/api/v1/session", "POST", {"bootstrap_secret": secret})
        self.csrf = headers["X-CSRF-Token"]
        if not self.csrf:
            raise RuntimeError("The local API did not return a CSRF token.")

    def close(self) -> None:
        with suppress(RuntimeError):
            self.request("/api/v1/session", "DELETE")

    def request(self, path, method="GET", body=None, *, key=None, content_type="application/json"):
        headers = {"Origin": ORIGIN, "Accept": "application/json"}
        if self.csrf:
            headers["X-CSRF-Token"] = self.csrf
        if key:
            headers["Idempotency-Key"] = key
        if body is not None:
            headers["Content-Type"] = content_type
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
        try:
            with self.opener.open(
                urllib.request.Request(API + path, data=body, headers=headers, method=method),
                timeout=15,
            ) as response:
                raw = response.read()
                return (json.loads(raw) if raw else None), response.headers
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"Local API returned HTTP {exc.code} for {method} {path}.") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError("The local VeriForge API is unavailable.") from exc

    def upload(self, dataset: str, version: int) -> str:
        boundary = "veriforge-" + uuid.uuid4().hex
        content = (FIXTURES / f"sales_v{version}.csv").read_bytes()
        body = (
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
                f'filename="sales-v{version}.csv"\r\nContent-Type: text/csv\r\n\r\n'
            ).encode()
            + content
            + f"\r\n--{boundary}--\r\n".encode()
        )
        result, _ = self.request(
            f"/api/v1/datasets/{dataset}/uploads",
            "POST",
            body,
            key=f"guided-sales-upload-v{version}",
            content_type=f"multipart/form-data; boundary={boundary}",
        )
        return result["upload_id"]

    def queue(self, dataset: str, version: int) -> str:
        # Recognize the same fixture from older Windows checkouts that used CRLF.
        raw = (FIXTURES / f"sales_v{version}.csv").read_bytes()
        normalized = raw.replace(b"\r\n", b"\n")
        hashes = {
            hashlib.sha256(normalized).hexdigest(),
            hashlib.sha256(normalized.replace(b"\n", b"\r\n")).hexdigest(),
        }
        cursor = None
        matches = []
        while True:
            suffix = "?limit=100" + ("&cursor=" + cursor if cursor else "")
            page, _ = self.request("/api/v1/runs" + suffix)
            for run in page["items"]:
                if run["dataset_id"] != dataset:
                    continue
                report, _ = self.request(f"/api/v1/runs/{run['run_id']}/report")
                if report["quality"]["input_sha256"] in hashes:
                    matches.append(run["run_id"])
            cursor = page["next_cursor"]
            if not cursor:
                break
        if len(matches) > 1:
            raise RuntimeError("Multiple matching synthetic runs exist. Review Pipeline runs.")
        if matches:
            return matches[0]
        upload = self.upload(dataset, version)
        result, _ = self.request(
            f"/api/v1/datasets/{dataset}/runs",
            "POST",
            {"upload_id": upload, "contract_version": 1},
            key=f"guided-sales-run-v{version}",
        )
        return result["run_id"]


def run_guided(step: str) -> dict:
    secret = (REPOSITORY_ROOT / "var" / "bootstrap.secret").read_text(encoding="utf-8")
    client = LocalClient(secret)
    try:
        return _run_guided(client, step)
    finally:
        client.close()


def _run_guided(client: LocalClient, step: str) -> dict:
    contract = json.loads((FIXTURES / "sales_contract.json").read_text(encoding="utf-8"))
    dataset, _ = client.request(
        "/api/v1/datasets",
        "POST",
        {"name": "VeriForge synthetic sales", "contract": contract},
        key="guided-sales-dataset-v1",
    )
    dataset_id = dataset["dataset_id"]
    first = client.queue(dataset_id, 1)
    deadline = time.monotonic() + 45
    while True:
        run, _ = client.request(f"/api/v1/runs/{first}")
        if run["status"] in {
            "AWAITING_APPROVAL",
            "PENDING_APPROVAL",
            "SUCCEEDED",
            "FAILED",
            "REJECTED",
        }:
            break
        approvals, _ = client.request("/api/v1/approvals")
        if any(item["run_id"] == first for item in approvals["items"]):
            break
        if time.monotonic() >= deadline:
            raise RuntimeError(
                "The worker is still processing. Check Pipeline runs and retry safely."
            )
        time.sleep(1)
    if step == "start":
        return {
            "dataset_id": dataset_id,
            "run_id": first,
            "status": run["status"],
            "next": "Review the proposal in Approval inbox, then run --step finish.",
        }
    if run["status"] != "SUCCEEDED":
        raise RuntimeError(
            "Approve the first run in the application and wait for success before finishing."
        )
    second = client.queue(dataset_id, 2)
    return {
        "dataset_id": dataset_id,
        "first_run_id": first,
        "second_run_id": second,
        "next": "Inspect Pipeline runs and Lakehouse for the second publication.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step", choices=("start", "finish"), required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(run_guided(args.step), indent=2))
    except (OSError, RuntimeError, KeyError) as exc:
        raise SystemExit(f"Guided demo stopped: {exc}") from exc
