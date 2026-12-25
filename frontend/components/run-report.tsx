"use client";

import { Activity, Bot, FileCheck2, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorState, LoadingState } from "@/components/ui";
import { ApiClientError, api } from "@/lib/api";
import type { RunReport } from "@/lib/types";
import { SnapshotPreview } from "@/components/snapshot-preview";

export function RunReportPanel({ runId }: { runId: string }) {
  const [report, setReport] = useState<RunReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<"quality" | "agents">("quality");

  const load = useCallback(async () => {
    try {
      setReport(await api.report(runId));
      setPending(false);
      setError(null);
    } catch (cause) {
      if (cause instanceof ApiClientError && cause.status === 409) {
        setPending(true);
        setError(null);
      } else {
        setError(cause instanceof Error ? cause.message : "Run report unavailable.");
      }
    } finally {
      setLoading(false);
    }
  }, [runId]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  return (
    <Card className="mt-5">
      <CardHeader
        eyebrow="Run evidence"
        title="Quality and agent report"
        description="Review the recorded data checks and execution provenance for this run."
        action={<Button variant="secondary" className="min-h-9 px-3 text-xs" onClick={() => { setLoading(true); void load(); }} disabled={loading}><RefreshCw size={14} aria-hidden="true" />Refresh report</Button>}
      />
      {loading ? <LoadingState label="Loading recorded report" /> : error ? <ErrorState message={error} onRetry={() => { setLoading(true); void load(); }} /> : pending || !report ? (
        <EmptyState icon={FileCheck2} title="Report is not available yet" description="The worker has not recorded a report for this run. Refresh after processing or review." />
      ) : (
        <>
          <div className="flex gap-2 border-b border-line px-5 py-3 md:px-6" role="group" aria-label="Report sections">
            <Button variant={tab === "quality" ? "primary" : "ghost"} className="min-h-9 px-3 text-xs" aria-pressed={tab === "quality"} onClick={() => setTab("quality")}><Activity size={14} aria-hidden="true" />Data quality</Button>
            <Button variant={tab === "agents" ? "primary" : "ghost"} className="min-h-9 px-3 text-xs" aria-pressed={tab === "agents"} onClick={() => setTab("agents")}><Bot size={14} aria-hidden="true" />Agent execution</Button>
          </div>
          {tab === "quality" ? <QualityPanel report={report} /> : <AgentPanel report={report} />}
        </>
      )}
    </Card>
  );
}

export function QualityPanel({ report }: { report: RunReport }) {
  const quality = report.quality;
  const metrics = [
    ["Raw rows", report.counts.raw_rows],
    ["Exact duplicates", report.counts.duplicate_rows],
    ["Candidate rows", report.counts.candidate_rows],
    ["Quarantined rows", report.counts.quarantined_rows],
    ["Published rows", report.counts.published_rows],
    ["Missing rows after deduplication", quality.missing_rows_after_dedupe],
    ["Missing cells after deduplication", quality.missing_cells_after_dedupe],
  ] as const;
  return (
    <div className="space-y-5 p-5 md:p-6">
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {metrics.filter(([, value]) => value !== undefined).map(([label, value]) => <div key={label} className="rounded-xl border border-line bg-subtle p-4"><p className="text-xs text-muted">{label}</p><p className="mt-2 text-xl font-semibold text-ink">{value?.toLocaleString()}</p></div>)}
      </div>
      <div className="grid gap-4 text-xs sm:grid-cols-2">
        <div><p className="text-muted">Source format</p><p className="mt-1 uppercase text-ink">{quality.source_format}</p></div>
        <div><p className="text-muted">Verification</p><p className="mt-1 text-ink">{report.verification?.status ?? "Not recorded"}{report.verification?.snapshot_id ? ` · ${report.verification.snapshot_id}` : ""}</p></div>
        <div className="sm:col-span-2"><p className="text-muted">Candidate hash</p><p className="mt-1 break-all font-mono text-ink">{quality.candidate_hash}</p></div>
      </div>
      {Object.entries(report.verification?.evidence?.numeric_aggregates ?? {}).length > 0 && (
        <div tabIndex={0} role="region" aria-label="Numeric aggregates" className="overflow-x-auto rounded-xl border border-line p-4">
          <h3 className="mb-3 text-sm font-semibold text-ink">Numeric aggregates</h3>
          <table className="w-full text-left text-xs text-ink">
            <thead className="text-muted"><tr><th>Field</th><th>Count</th><th>Min</th><th>Max</th><th>Sum</th></tr></thead>
            <tbody>{Object.entries(report.verification?.evidence?.numeric_aggregates ?? {}).map(([field, values]) => (
              <tr key={field}><td className="py-2">{field}</td><td>{values.non_null_count ?? "—"}</td><td>{values.min ?? "—"}</td><td>{values.max ?? "—"}</td><td>{values.status ?? values.sum ?? "—"}</td></tr>
            ))}</tbody>
          </table>
        </div>
      )}
      <div className="rounded-xl border border-line">
        <div className="flex items-center justify-between px-4 py-3"><h3 className="text-sm font-semibold text-ink">Rule violations</h3><Badge tone={quality.violations.length ? "warning" : "good"}>{quality.violations.length}</Badge></div>
        {quality.violations.length ? <div tabIndex={0} role="region" aria-label="Rule violations" className="max-h-80 overflow-auto"><table className="w-full text-left text-xs"><thead className="text-muted"><tr><th className="px-4 py-2">Source row</th><th className="px-4 py-2">Field</th><th className="px-4 py-2">Rule</th></tr></thead><tbody className="divide-y divide-line">{quality.violations.map((violation, index) => <tr key={`${violation.ordinal}-${violation.rule_id}-${index}`} className="text-ink"><td className="px-4 py-2">{violation.ordinal}</td><td className="px-4 py-2">{violation.field}</td><td className="px-4 py-2">{violation.code}</td></tr>)}</tbody></table></div> : <p className="px-4 pb-4 text-xs text-muted">No violations recorded.</p>}
      </div>
      {report.verification?.status === "VERIFIED" && report.verification.snapshot_id && <SnapshotPreview key={report.verification.snapshot_id} datasetId={report.dataset_id} snapshotId={report.verification.snapshot_id} />}
    </div>
  );
}

export function AgentPanel({ report }: { report: RunReport }) {
  const agents = report.agents;
  if (!agents || agents.agent_records.length === 0) return <EmptyState icon={Bot} title="No agent execution records" description="The report contains no recorded role executions." />;
  const failedProviderCall = agents.agent_records.some((record) => record.outcome.toUpperCase() === "FAILED" && record.mode.toLowerCase() === "model");
  const successfulRulesCall = agents.agent_records.some((record) => record.outcome.toUpperCase() === "SUCCESS" && record.mode.toLowerCase() === "rules");
  const rulesFallbackUsed = agents.mode.toLowerCase() === "rules" && failedProviderCall && successfulRulesCall;
  return (
    <div className="space-y-3 p-5 md:p-6">
      <p className="text-sm text-muted">Execution mode <Badge tone="cyan">{agents.mode}</Badge>{agents.graph_version && <span className="ml-2 text-muted">Workflow {displayVersion(agents.graph_version)}</span>}</p>
      {rulesFallbackUsed && <div role="status" className="rounded-xl border border-warning bg-warning-soft p-4"><p className="text-sm font-semibold text-warning">Deterministic rules fallback used</p><p className="mt-1 text-xs leading-5 text-warning">A configured model call failed. No successful model response is recorded for this workflow; the role results below came from the rules provider.</p></div>}
      {agents.agent_records.map((record, index) => <div key={`${record.role}-${index}`} className="rounded-xl border border-line bg-subtle p-4"><div className="flex flex-wrap items-center justify-between gap-3"><h3 className="text-sm font-semibold capitalize text-ink">{record.role}</h3><Badge tone={record.outcome === "SUCCESS" ? "good" : "warning"}>{record.outcome}</Badge></div><dl className="mt-3 grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4"><AgentField label="Provider" value={record.provider} /><AgentField label="Mode" value={record.mode} /><AgentField label="Latency" value={`${record.latency_ms} ms`} /><AgentField label="Attempts" value={String(record.attempts)} /><AgentField label="Model" value={record.model ?? "None reported"} /><AgentField label="Prompt version" value={displayVersion(record.prompt_version)} />{record.error_code && <AgentField label="Error" value={record.error_code} />}</dl></div>)}
    </div>
  );
}

function displayVersion(version: string) {
  return version.replace(/^lakeguard-agent-(v\d+)$/, "$1");
}

function AgentField({ label, value }: { label: string; value: string }) {
  return <div><dt className="text-muted">{label}</dt><dd className="mt-1 break-words text-ink">{value}</dd></div>;
}
