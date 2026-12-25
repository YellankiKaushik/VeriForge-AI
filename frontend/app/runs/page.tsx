"use client";

import { Activity, RefreshCw } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorState, LoadingState, PageHeading } from "@/components/ui";
import { api } from "@/lib/api";
import type { RunSummary } from "@/lib/types";

export default function RunsPage() {
  const [runs, setRuns] = useState<RunSummary[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState("ALL");
  const load = useCallback(async () => {
    try {
      setRuns((await api.runs()).items);
      setError(null);
    }
    catch (cause) { setRuns(null); setError(cause instanceof Error ? cause.message : "Run history unavailable."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);
  useEffect(() => {
    if (!runs?.some((run) => ["QUEUED", "RUNNING", "VERIFYING", "PUBLISHING", "RETRY_WAIT"].includes(run.status))) return;
    const timer = window.setInterval(() => void load(), 3000);
    return () => window.clearInterval(timer);
  }, [runs, load]);
  const statuses = [...new Set(runs?.map((run) => run.status) ?? [])].sort();
  const visibleRuns = runs?.filter((run) => statusFilter === "ALL" || run.status === statusFilter) ?? [];

  return (
    <>
      <PageHeading eyebrow="Execution history" title="Pipeline runs" description="Admission, processing, review, verification, and terminal state from the durable run registry." action={<Button variant="secondary" onClick={() => { setLoading(true); void load(); }} disabled={loading}><RefreshCw size={15} aria-hidden="true" />Refresh</Button>} />
      <Card>
        <CardHeader eyebrow="Runs" title="Recent activity" description="Open a run to see its actual event sequence, row counts, and execution provenance." />
        {!loading && !error && Boolean(runs?.length) && <div className="flex flex-wrap items-center gap-3 border-b border-line px-5 py-3 md:px-6">
          <label htmlFor="run-status-filter" className="text-sm font-medium text-ink">Filter loaded runs by status</label>
          <select id="run-status-filter" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="min-h-10 rounded-lg border border-line bg-surface px-3 text-sm text-ink">
            <option value="ALL">All statuses</option>{statuses.map((status) => <option key={status} value={status}>{status.replaceAll("_", " ")}</option>)}
          </select>
        </div>}
        {loading ? <LoadingState label="Loading pipeline runs" /> : error ? <ErrorState message={error} onRetry={() => void load()} /> : runs?.length === 0 ? <EmptyState icon={Activity} title="No runs recorded" description="Runs appear when an upload is admitted into the persistent job queue." action={{ label: "View data sources", href: "/datasets" }} /> : runs && visibleRuns.length === 0 ? <EmptyState title="No matching runs" description="Choose another status to see the loaded runs." /> : runs ? (
          <div className="overflow-x-auto" role="region" aria-label="Pipeline run history" tabIndex={0}><p className="px-4 py-2 text-xs text-muted sm:hidden">Scroll horizontally to see all columns.</p><table className="w-full min-w-[720px] text-left text-sm"><thead className="text-[10px] font-bold uppercase tracking-[0.15em] text-muted"><tr><th className="px-6 py-3">Run ID</th><th className="px-4 py-3">Dataset</th><th className="px-4 py-3">State</th><th className="px-4 py-3">Mode</th><th className="px-6 py-3 text-right">Created</th></tr></thead><tbody className="divide-y divide-line">{visibleRuns.map((run) => <tr key={run.run_id} className="hover:bg-subtle"><td className="px-6 py-4"><Link href={`/runs/${encodeURIComponent(run.run_id)}`} className="font-mono text-xs text-accent-strong hover:underline">{run.run_id}</Link></td><td className="px-4 py-4 text-ink">{run.dataset_name ?? run.dataset_id}</td><td className="px-4 py-4"><StatusBadge status={run.status} /></td><td className="px-4 py-4 text-xs text-muted">{run.mode ?? "Not reported"}</td><td className="px-6 py-4 text-right text-xs text-muted">{formatDate(run.created_at)}</td></tr>)}</tbody></table></div>
        ) : <EmptyState title="No run data" description="The API returned an empty run response." />}
      </Card>
    </>
  );
}

export function StatusBadge({ status }: { status: RunSummary["status"] }) {
  const tone = status === "SUCCEEDED" ? "good" : ["FAILED", "RECOVERY_REQUIRED"].includes(status) ? "danger" : status === "WAITING_APPROVAL" ? "warning" : "cyan";
  return <Badge tone={tone}>{status.replaceAll("_", " ")}</Badge>;
}

function formatDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? "—" : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}
