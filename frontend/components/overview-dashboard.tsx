"use client";

import { Activity, ArrowUpRight, Database, ShieldAlert, Sparkles } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api, readAllPages } from "@/lib/api";
import type { ApprovalProposal, DatasetSummary, RunSummary } from "@/lib/types";
import { Badge, Card, CardHeader, EmptyState, ErrorState, LoadingState, PageHeading, StatCard } from "@/components/ui";

type DashboardData = {
  datasets: DatasetSummary[] | null;
  runs: RunSummary[] | null;
  approvals: ApprovalProposal[] | null;
  errors: string[];
};

const initialData: DashboardData = { datasets: null, runs: null, approvals: null, errors: [] };

export function OverviewDashboard() {
  const [data, setData] = useState(initialData);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    const [datasets, runs, approvals] = await Promise.allSettled([
      readAllPages((cursor) => api.datasets(100, cursor)),
      readAllPages((cursor) => api.runs(100, cursor)),
      readAllPages((cursor) => api.approvals("PENDING", cursor)),
    ]);
    const errors: string[] = [];
    const next: DashboardData = { datasets: null, runs: null, approvals: null, errors };
    if (datasets.status === "fulfilled") next.datasets = datasets.value;
    else errors.push(datasets.reason instanceof Error ? datasets.reason.message : "Datasets unavailable.");
    if (runs.status === "fulfilled") next.runs = runs.value;
    else errors.push(runs.reason instanceof Error ? runs.reason.message : "Runs unavailable.");
    if (approvals.status === "fulfilled") next.approvals = approvals.value;
    else errors.push(approvals.reason instanceof Error ? approvals.reason.message : "Approvals unavailable.");
    setData(next);
    setLoading(false);
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => void refresh(), 0);
    return () => window.clearTimeout(timer);
  }, [refresh]);

  const activeRuns = data.runs?.filter((run) => ["QUEUED", "RUNNING", "VERIFYING", "PUBLISHING", "RETRY_WAIT"].includes(run.status)).length;
  const latestRuns = data.runs?.slice(0, 5) ?? [];

  return (
    <>
      <PageHeading
        eyebrow="Operational overview"
        title="Data you can trust."
        description="A live view of registered sources, pipeline execution, and decisions waiting for an operator. Every number on this page comes from the local LakeGuard API."
        action={<span className="inline-flex items-center gap-2 rounded-xl border border-white/[0.08] bg-white/[0.025] px-3.5 py-2.5 text-xs text-slate-400"><span className="size-1.5 rounded-full bg-cyan-200" /> Local control plane</span>}
      />

      {loading && <Card><LoadingState /></Card>}
      {!loading && data.errors.length === 3 && <Card><ErrorState message={data.errors[0]} onRetry={() => { setLoading(true); void refresh(); }} /></Card>}
      {!loading && data.errors.length > 0 && data.errors.length < 3 && (
        <Card className="mb-5"><ErrorState title="Some overview data could not be loaded" message={data.errors.join(" ")} onRetry={() => { setLoading(true); void refresh(); }} /></Card>
      )}

      {!loading && (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {data.datasets && <StatCard label="Registered datasets" value={data.datasets.length} note="Sources in the local catalog" icon={Database} tone="cyan" />}
          {data.runs && <StatCard label="Active runs" value={activeRuns ?? 0} note="Queued or processing now" icon={Activity} tone="blue" />}
          {data.approvals && <StatCard label="Awaiting approval" value={data.approvals.length} note="Operator decisions pending" icon={ShieldAlert} tone="amber" />}
          {data.runs && <StatCard label="Completed runs" value={data.runs.filter((run) => run.status === "SUCCEEDED").length} note="Verified terminal runs" icon={Sparkles} tone="green" />}
        </div>
      )}

      <div className="mt-6 grid gap-5 xl:grid-cols-[1.45fr_0.8fr]">
        <Card>
          <CardHeader eyebrow="Execution" title="Recent pipeline runs" description="Current run states from the operational database." action={<Link href="/runs" className="text-xs font-semibold text-cyan-200 hover:text-cyan-100">All runs <span aria-hidden="true">→</span></Link>} />
          {loading ? <LoadingState label="Loading run history" /> : data.runs?.length === 0 ? <EmptyState icon={Activity} title="No pipeline runs yet" description="Run history will appear here after a dataset is processed by the worker." action={{ label: "View data sources", href: "/datasets" }} /> : data.runs ? (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[520px] text-left text-sm">
                <thead className="text-[10px] font-bold uppercase tracking-[0.15em] text-slate-500"><tr><th className="px-6 py-3">Run</th><th className="px-4 py-3">Dataset</th><th className="px-4 py-3">State</th><th className="px-6 py-3 text-right">Created</th></tr></thead>
                <tbody className="divide-y divide-white/[0.05]">
                  {latestRuns.map((run) => (
                    <tr key={run.run_id} className="hover:bg-white/[0.02]">
                      <td className="px-6 py-4"><Link href={`/runs/${encodeURIComponent(run.run_id)}`} className="font-mono text-xs text-cyan-100 hover:underline">{run.run_id.slice(0, 8)}</Link></td>
                      <td className="px-4 py-4 text-slate-300">{run.dataset_name ?? run.dataset_id.slice(0, 8)}</td>
                      <td className="px-4 py-4"><RunBadge status={run.status} /></td>
                      <td className="px-6 py-4 text-right text-xs text-slate-500">{formatDate(run.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <EmptyState title="Run data unavailable" description="The API did not return a run list." />}
        </Card>

        <div className="space-y-5">
          <Card>
            <CardHeader eyebrow="Approvals" title="Operator queue" description="Changes stay paused until a human decision is recorded." action={<Link href="/approvals" aria-label="Open approval inbox" className="grid size-8 place-items-center rounded-lg text-slate-400 hover:bg-white/[0.05] hover:text-white"><ArrowUpRight size={16} aria-hidden="true" /></Link>} />
            {loading ? <LoadingState label="Loading approval queue" /> : data.approvals?.length === 0 ? <EmptyState icon={ShieldAlert} title="No pending decisions" description="The approval inbox will show real proposals created by a pipeline run." /> : data.approvals ? (
              <div className="space-y-3 p-5">
                {data.approvals.slice(0, 3).map((proposal) => <div key={proposal.approval_id} className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3.5"><div className="flex items-center justify-between gap-3"><p className="truncate text-sm font-medium text-slate-200">{proposal.dataset_name ?? `Run ${proposal.run_id.slice(0, 8)}`}</p><Badge tone="warning">Review</Badge></div><p className="mt-2 line-clamp-2 text-xs leading-5 text-slate-500">{proposal.rationale}</p></div>)}
              </div>
            ) : <EmptyState title="Approval data unavailable" description="The API did not return approval proposals." />}
          </Card>
          <Card className="overflow-hidden">
            <div className="bg-gradient-to-br from-cyan-300/[0.09] via-teal-300/[0.04] to-transparent p-5">
              <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-cyan-100/70">Data integrity</p>
              <h2 className="mt-2 text-base font-semibold text-white">Historical trends need history.</h2>
              <p className="mt-2 text-sm leading-6 text-slate-400">Quality charts appear once verified reports contain comparable snapshots. LakeGuard does not invent trend data.</p>
              <Link href="/lakehouse" className="mt-4 inline-flex items-center gap-1.5 text-xs font-bold text-cyan-100 hover:text-white">Explore snapshot history <ArrowUpRight size={14} aria-hidden="true" /></Link>
            </div>
          </Card>
        </div>
      </div>
    </>
  );
}

function RunBadge({ status }: { status: RunSummary["status"] }) {
  const tone = status === "SUCCEEDED" ? "good" : status === "FAILED" || status === "RECOVERY_REQUIRED" ? "danger" : status === "WAITING_APPROVAL" ? "warning" : "cyan";
  return <Badge tone={tone}>{status.replaceAll("_", " ")}</Badge>;
}

function formatDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? "—" : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}
