export type CursorPage<T> = {
  items: T[];
  next_cursor: string | null;
};

export type DatasetSummary = {
  dataset_id: string;
  name: string;
  status: "ACTIVE" | "ARCHIVED";
  contract_version: number;
  contract_hash?: string;
  created_at: string;
  latest_run?: RunSummary | null;
};

export type RunStatus =
  | "QUEUED"
  | "RUNNING"
  | "WAITING_APPROVAL"
  | "VERIFYING"
  | "PUBLISHING"
  | "SUCCEEDED"
  | "REJECTED"
  | "FAILED"
  | "RETRY_WAIT"
  | "RECOVERY_REQUIRED";

export type RunCounts = {
  raw_rows?: number;
  duplicate_rows?: number;
  quarantined_rows?: number;
  published_rows?: number;
  candidate_rows?: number;
  unique_rows?: number;
  pending_review_rows?: number;
};

export type RunSummary = {
  run_id: string;
  dataset_id: string;
  dataset_name?: string;
  status: RunStatus;
  counts?: RunCounts | null;
  mode?: string | null;
  error_code?: string | null;
  created_at: string;
  finished_at?: string | null;
};

export type RunEvent = {
  seq: number;
  event_type: string;
  occurred_at: string;
  payload: Record<string, unknown>;
};

export type RepairOperation = {
  op_id?: string;
  type: string;
  rule_id?: string;
  column?: string;
  row_ordinals?: number[];
  parameters?: Record<string, unknown>;
};

export type ApprovalProposal = {
  approval_id: string;
  proposal_id: string;
  run_id: string;
  dataset_name?: string;
  revision: number;
  proposal_hash: string;
  status: "PENDING" | "APPROVED" | "REJECTED" | "SUPERSEDED" | "EXPIRED";
  rationale: string;
  operations: RepairOperation[];
  preview?: {
    affected_rows?: number;
    before_rows?: number;
    after_rows?: number;
  };
  expires_at: string;
};

export type SnapshotSummary = {
  snapshot_id: string;
  parent_snapshot_id?: string | null;
  committed_at: string;
  row_count?: number | null;
  operation?: string;
  candidate_hash?: string;
};

export type GoldHistory = {
  table_identifier: string;
  items: {
    snapshot_id: string;
    is_current: boolean;
    operation_id: string | null;
    source_silver_snapshot_id: string;
    source_candidate_hash: string;
    order_count: number;
    total_amount: string;
  }[];
};

export type SnapshotComparison = {
  from_rows: number;
  to_rows: number;
  delta: number;
  comparison_mode: string;
};

export type Health = {
  status: string;
  dependencies?: Record<string, string | { status?: string; detail?: string }>;
  worker?: { status?: string; heartbeat_at?: string | null };
  provider?: { mode?: string; status?: string; model?: string | null };
};

export type DatasetDetail = DatasetSummary & {
  contract: Record<string, unknown>;
  schedule?: { enabled: boolean; interval_seconds: number } | null;
};

export type QualityReport = {
  input_sha256: string;
  schema_hash: string;
  candidate_hash: string;
  source_format: "csv" | "json";
  missing_cells_before_dedupe: number;
  missing_rows_before_dedupe: number;
  missing_cells_after_dedupe: number;
  missing_rows_after_dedupe: number;
  field_missing_counts: Record<string, number>;
  violations: Array<{ ordinal: number; field: string; rule_id: string; code: string }>;
};

export type AgentRecord = {
  role: string;
  provider: string;
  model?: string | null;
  prompt_version: string;
  mode: string;
  latency_ms: number;
  attempts: number;
  input_tokens?: number | null;
  output_tokens?: number | null;
  outcome: string;
  error_code?: string | null;
};

export type RunReport = {
  run_id: string;
  dataset_id: string;
  status: RunStatus;
  counts: RunCounts;
  quality: QualityReport;
  verification: {
    status: string;
    snapshot_id?: string | null;
    evidence?: { numeric_aggregates?: Record<string, { non_null_count?: number; min?: string | null; max?: string | null; sum?: string | null; status?: string }> };
  } | null;
  agents: { mode: string; graph_version?: string; agent_records: AgentRecord[] } | null;
};

export type AuditEvent = {
  id: string;
  actor_id: string;
  action: string;
  resource_type: string;
  resource_id: string;
  correlation_id: string;
  result: string;
  payload: Record<string, unknown>;
  occurred_at: string;
};

export type StandardError = {
  error?: {
    code?: string;
    message?: string;
    correlation_id?: string;
    details?: Array<{ field?: string; message?: string }>;
  };
};
