"use client";

import { Activity, Bot, RefreshCw } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { AgentPanel, QualityPanel } from "@/components/run-report";
import { Button, Card, CardHeader, EmptyState, ErrorState, LoadingState, PageHeading } from "@/components/ui";
import { ApiClientError, api } from "@/lib/api";
import type { RunReport, RunSummary } from "@/lib/types";

export function OperationsExplorer({ kind }: { kind: "quality" | "agents" }) {
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [selected, setSelected] = useState("");
  const [report, setReport] = useState<RunReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [revision, setRevision] = useState(0);
  const load = useCallback(async () => {
    try {
      const items = (await api.runs(100)).items;
      setRuns(items);
      setSelected((current) => items.some((run) => run.run_id === current) ? current : items[0]?.run_id ?? "");
      setRevision((current) => current + 1);
      setError(null);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Run history unavailable.");
    } finally { setLoading(false); }
  }, []);
  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);
  useEffect(() => {
    let cancelled = false;
    if (!selected) return;
    const timer = window.setTimeout(() => {
      setReport(null);
      setPending(false);
      void api.report(selected).then((value) => {
        if (!cancelled) { setReport(value); setError(null); }
      }).catch((cause: unknown) => {
        if (cancelled) return;
        if (cause instanceof ApiClientError && cause.status === 409) setPending(true);
        else setError(cause instanceof Error ? cause.message : "Report unavailable.");
      });
    }, 0);
    return () => { cancelled = true; window.clearTimeout(timer); };
  }, [selected, revision]);
  const quality = kind === "quality";
  return <>
    <PageHeading eyebrow="Execution evidence" title={quality ? "Data quality" : "Agent operations"}
      description={quality ? "Inspect deterministic checks, row counts and verification for a recorded run." : "Inspect actual role executions, provider provenance and outcomes for a recorded run."}
      action={<Button variant="secondary" onClick={() => void load()}><RefreshCw size={15} aria-hidden="true" />Refresh runs</Button>} />
    <Card>
      <CardHeader eyebrow="Run selection" title={quality ? "Quality analytics" : "Execution records"} />
      {loading ? <LoadingState label="Loading runs" /> : error ? <ErrorState message={error} onRetry={() => void load()} /> : runs.length === 0 ?
        <EmptyState icon={quality ? Activity : Bot} title="No runs recorded" description="Run a dataset to see its recorded evidence here." action={{ label: "View data sources", href: "/datasets" }} /> : <>
          <div className="space-y-3 border-b border-white/[0.06] p-5 md:p-6">
            <label className="block text-xs font-semibold text-slate-300" htmlFor="evidence-run">Pipeline run</label>
            <select id="evidence-run" className="w-full rounded-xl border border-white/10 bg-slate-950 p-3 text-sm text-slate-200" value={selected} onChange={(event) => setSelected(event.target.value)}>
              {runs.map((run) => <option key={run.run_id} value={run.run_id}>{run.dataset_name ?? run.dataset_id} · {run.status} · {run.run_id}</option>)}
            </select>
            <Link className="text-xs text-cyan-200 hover:underline" href={`/runs/${selected}`}>Open run details →</Link>
          </div>
          {pending ? <EmptyState title="Report is not available yet" description="The worker has not recorded this report. Select another run or open its details." /> : !report ? <LoadingState label="Loading run evidence" /> : quality ? <QualityPanel report={report} /> : <AgentPanel report={report} />}
        </>}
    </Card>
  </>;
}
