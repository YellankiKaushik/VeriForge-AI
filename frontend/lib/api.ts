import type {
  ApprovalProposal,
  AuditEvent,
  CursorPage,
  DatasetDetail,
  DatasetSummary,
  Health,
  GoldHistory,
  RepairOperation,
  RunEvent,
  RunReport,
  RunSummary,
  SnapshotSummary,
  SnapshotComparison,
  StandardError,
} from "@/lib/types";

let csrfToken: string | null = null;

export class ApiClientError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
    readonly correlationId?: string,
  ) {
    super(message);
    this.name = "ApiClientError";
  }
}

export function setCsrfToken(token: string | null) {
  csrfToken = token;
}

async function request<T>(path: string, init: RequestInit = {}, acceptedStatuses: number[] = []): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body && !(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (init.method && !["GET", "HEAD"].includes(init.method.toUpperCase())) {
    if (csrfToken) headers.set("X-CSRF-Token", csrfToken);
    if (!headers.has("Idempotency-Key")) headers.set("Idempotency-Key", crypto.randomUUID());
  }

  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      ...init,
      headers,
      credentials: "same-origin",
      cache: "no-store",
    });
  } catch {
    throw new ApiClientError(
      "The local VeriForge API is not reachable. Start the API and worker, then try again.",
      0,
      "API_UNAVAILABLE",
    );
  }

  if (!response.ok && !acceptedStatuses.includes(response.status)) {
    let detail: StandardError & { detail?: unknown } = {};
    try {
      detail = (await response.json()) as StandardError & { detail?: unknown };
    } catch {
      // Keep the user-facing error generic when a proxy or server returns non-JSON.
    }
    throw new ApiClientError(
      response.status === 401
        ? "Sign in with the local operator secret to view VeriForge data."
        : detail.detail === "dataset_run_conflict"
          ? "This dataset already has an active run. Wait for it to finish before starting another."
          : detail.error?.message ?? `VeriForge returned HTTP ${response.status}.`,
      response.status,
      detail.error?.code,
      detail.error?.correlation_id,
    );
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export async function readAllPages<T>(
  fetchPage: (cursor: string | null) => Promise<CursorPage<T>>,
): Promise<T[]> {
  const items: T[] = [];
  const seen = new Set<string>();
  let cursor: string | null = null;
  do {
    const page = await fetchPage(cursor);
    items.push(...page.items);
    cursor = page.next_cursor;
    if (cursor && seen.has(cursor)) throw new ApiClientError("The API returned a repeated page cursor.", 502);
    if (cursor) seen.add(cursor);
  } while (cursor);
  return items;
}

export const api = {
  gold: (datasetId: string) => request<GoldHistory>(`/datasets/${encodeURIComponent(datasetId)}/gold`),
  login: async (bootstrapSecret: string) => {
    const response = await fetch("/api/v1/session", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      credentials: "same-origin",
      body: JSON.stringify({ bootstrap_secret: bootstrapSecret }),
      cache: "no-store",
    });
    if (!response.ok) throw new ApiClientError("Could not open a VeriForge session.", response.status);
    const token = response.headers.get("X-CSRF-Token");
    if (!token) throw new ApiClientError("The API did not return a CSRF token.", 502);
    setCsrfToken(token);
  },
  logout: () => request<void>("/session", { method: "DELETE" }),
  health: () => request<Health>("/health/ready", {}, [503]),
  datasets: (limit = 100, cursor?: string | null) => {
    const query = new URLSearchParams({ limit: String(limit) });
    if (cursor) query.set("cursor", cursor);
    return request<CursorPage<DatasetSummary>>(`/datasets?${query.toString()}`);
  },
  dataset: (id: string) => request<DatasetDetail>(`/datasets/${encodeURIComponent(id)}`),
  createDataset: (name: string, contract: Record<string, unknown>) =>
    request<{ dataset_id: string; contract_version: number }>("/datasets", {
      method: "POST",
      body: JSON.stringify({ name, contract }),
    }),
  upload: (datasetId: string, file: File) => {
    const form = new FormData();
    form.set("file", file);
    return request<{ upload_id: string; sha256: string; bytes: number }>(
      `/datasets/${encodeURIComponent(datasetId)}/uploads`,
      { method: "POST", body: form },
    );
  },
  startRun: (datasetId: string, uploadId: string, contractVersion: number) =>
    request<{ run_id: string; status: string }>(`/datasets/${encodeURIComponent(datasetId)}/runs`, {
      method: "POST",
      body: JSON.stringify({ upload_id: uploadId, contract_version: contractVersion }),
    }),
  runs: (limit = 100, cursor?: string | null) => {
    const query = new URLSearchParams({ limit: String(limit) });
    if (cursor) query.set("cursor", cursor);
    return request<CursorPage<RunSummary>>(`/runs?${query.toString()}`);
  },
  run: (runId: string) => request<RunSummary>(`/runs/${encodeURIComponent(runId)}`),
  cancelRun: (runId: string) => request<RunSummary>(`/runs/${encodeURIComponent(runId)}/cancel`, { method: "POST" }),
  report: (runId: string) => request<RunReport>(`/runs/${encodeURIComponent(runId)}/report`),
  audit: (cursor?: string | null) => {
    const query = new URLSearchParams({ limit: "100" });
    if (cursor) query.set("cursor", cursor);
    return request<CursorPage<AuditEvent>>(`/audit?${query.toString()}`);
  },
  events: (runId: string, cursor?: string | null) => {
    const query = new URLSearchParams({ limit: "100" });
    if (cursor) query.set("cursor", cursor);
    return request<CursorPage<RunEvent>>(
      `/runs/${encodeURIComponent(runId)}/events?${query.toString()}`,
    );
  },
  approvals: (status = "PENDING", cursor?: string | null) => {
    const query = new URLSearchParams({ status, limit: "100" });
    if (cursor) query.set("cursor", cursor);
    return request<CursorPage<ApprovalProposal>>(`/approvals?${query.toString()}`);
  },
  decide: (
    approvalId: string,
    decision: "approve" | "reject" | "edit",
    revision: number,
    proposalHash: string,
    reason: string,
    operations?: RepairOperation[],
  ) =>
    request<{ approval_id: string; status: string }>(
      `/approvals/${encodeURIComponent(approvalId)}/decision`,
      {
        method: "POST",
        body: JSON.stringify({ decision, revision, proposal_hash: proposalHash, reason, operations }),
      },
    ),
  snapshots: (datasetId: string) =>
    request<CursorPage<SnapshotSummary>>(
      `/datasets/${encodeURIComponent(datasetId)}/snapshots?limit=100`,
    ),
  schedule: (datasetId: string, enabled: boolean, intervalSeconds: number) =>
    request<{ enabled: boolean; interval_seconds: number; next_due_at?: string | null }>(
      `/datasets/${encodeURIComponent(datasetId)}/schedule`,
      {
        method: "PUT",
        body: JSON.stringify({ enabled, interval_seconds: intervalSeconds }),
      },
    ),
  compare: (datasetId: string, fromSnapshot: string, toSnapshot: string) => {
    const query = new URLSearchParams({ from_snapshot: fromSnapshot, to_snapshot: toSnapshot });
    return request<SnapshotComparison>(
      `/datasets/${encodeURIComponent(datasetId)}/compare?${query.toString()}`,
    );
  },
  exportSnapshot: async (datasetId: string, snapshotId: string) => {
    const query = new URLSearchParams({ snapshot_id: snapshotId });
    const response = await fetch(`/api/v1/datasets/${encodeURIComponent(datasetId)}/export?${query.toString()}`, {
      credentials: "same-origin",
      cache: "no-store",
    });
    if (!response.ok) throw new ApiClientError(`Export request returned HTTP ${response.status}.`, response.status);
    return response.blob();
  },
};
