"use client";

import { ArrowLeft, RefreshCw } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorState, LoadingState, PageHeading } from "@/components/ui";
import { api } from "@/lib/api";
import type { RunEvent, RunSummary } from "@/lib/types";
import { StatusBadge } from "@/app/runs/page";
import { RunReportPanel } from "@/components/run-report";
import { useSession } from "@/components/session-provider";

const ACTIVE = new Set<RunSummary["status"]>(["QUEUED", "RUNNING", "VERIFYING", "PUBLISHING", "RETRY_WAIT"]);

export default function RunDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { canMutate } = useSession();
  const [cancelling, setCancelling] = useState(false);
  const [run, setRun] = useState<RunSummary | null>(null);
  const [events, setEvents] = useState<RunEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [detail, eventPage] = await Promise.all([api.run(id), api.events(id)]);
      setRun(detail);
      setEvents(eventPage.items);
      setError(null);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Run state unavailable.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  const isActive = Boolean(run && ACTIVE.has(run.status));
  async function cancelRun() {
    setCancelling(true);
    try { await api.cancelRun(id); await load(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Cancellation failed."); }
    finally { setCancelling(false); }
  }
  useEffect(() => {
    if (!isActive) return;
    const timer = window.setInterval(() => void load(), 2_000);
    return () => window.clearInterval(timer);
  }, [isActive, load]);

  return (
    <>
      <Link href="/runs" className="mb-5 inline-flex items-center gap-2 text-xs font-semibold text-muted hover:text-accent-strong"><ArrowLeft size={14} aria-hidden="true" /> All runs</Link>
      {!run && <PageHeading eyebrow="Pipeline runs" title="Run detail" description="Inspect the selected run and its recorded events." />}
      {loading && !run ? <Card><LoadingState label="Loading run state and events" /></Card> : error && !run ? <Card><ErrorState message={error} onRetry={() => { setLoading(true); void load(); }} /></Card> : run ? (
        <>
          <PageHeading eyebrow="Run detail" title={`Run ${run.run_id.slice(0, 8)}`} description={`Run ${run.run_id} · dataset ${run.dataset_name ?? run.dataset_id}`} action={<div className="flex items-center gap-2"><StatusBadge status={run.status} /><Button variant="secondary" onClick={() => { setLoading(true); void load(); }}><RefreshCw size={14} aria-hidden="true" />Refresh</Button></div>} />
          {canMutate && ["QUEUED", "RETRY_WAIT"].includes(run.status) && <div className="mb-5"><Button variant="danger" disabled={cancelling} onClick={() => void cancelRun()}>{cancelling ? "Cancelling…" : "Cancel queued run"}</Button></div>}
          {run.error_code === "OPERATOR_CANCELLED" && <p role="status" className="mb-5 text-sm text-ink">The operator cancelled this run before processing.</p>}
          {error && <Card className="mb-5"><ErrorState title="Run detail is partially stale" message={error} onRetry={() => { setLoading(true); void load(); }} /></Card>}
          <div className="grid items-start gap-5 xl:grid-cols-[0.9fr_1.1fr]">
            <Card>
              <CardHeader eyebrow="Execution report" title="Observed run counts" description="Counts are shown only when the backend has recorded them." />
              {run.counts ? <dl className="grid grid-cols-2 gap-3 p-5 md:p-6">{Object.entries(run.counts).filter(([, value]) => value !== undefined).map(([name, value]) => <div key={name} className="rounded-xl border border-line bg-subtle p-4"><dt className="text-xs text-muted">{name.replaceAll("_", " ")}</dt><dd className="mt-2 text-2xl font-semibold text-ink">{value?.toLocaleString()}</dd></div>)}</dl> : <EmptyState title="Counts are not available yet" description="The report will populate after the worker records the profile and row dispositions." />}
              <div className="grid gap-3 border-t border-line p-5 text-xs sm:grid-cols-2 md:p-6"><InfoField label="Execution mode" value={run.mode ?? "Not reported"} /><InfoField label="Error code" value={run.error_code ?? "None recorded"} /><InfoField label="Created" value={formatDate(run.created_at)} /><InfoField label="Finished" value={run.finished_at ? formatDate(run.finished_at) : "Not finished"} /></div>
              {run.status === "WAITING_APPROVAL" && <div className="px-5 pb-5 md:px-6"><Link href="/approvals" className="text-xs font-bold text-warning hover:text-warning">Open pending approval <span aria-hidden="true">→</span></Link></div>}
            </Card>
            <Card>
              <CardHeader eyebrow="Audit trail" title="Run event timeline" description="Events are ordered by server sequence; payloads contain redacted metadata only." action={<Badge tone="neutral">{events.length} events</Badge>} />
              {events.length === 0 ? <EmptyState title="No events returned" description="The API has not recorded events for this run yet." /> :
                <ol className="divide-y divide-line">{events.map((event) =>
                  <li key={event.seq} className="flex gap-4 px-5 py-4 md:px-6">
                    <span className="grid size-7 shrink-0 place-items-center rounded-full bg-accent-soft font-mono text-xs text-accent-strong">{event.seq}</span>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-sm font-semibold text-ink">{event.event_type.replaceAll(".", " · ").replaceAll("_", " ")}</p>
                        <time className="text-xs text-muted">{formatDate(event.occurred_at)}</time>
                      </div>
                      <details className="mt-2">
                        <summary className="cursor-pointer text-xs text-accent-strong">Event details</summary>
                        <pre tabIndex={0} role="region" aria-label="Run event payload" className="mt-2 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-subtle p-3 font-mono text-xs leading-5 text-muted">{JSON.stringify(event.payload, null, 2)}</pre>
                      </details>
                    </div>
                  </li>
                )}</ol>}
            </Card>
          </div>
          <RunReportPanel runId={run.run_id} />
        </>
      ) : <Card><EmptyState title="Run not found" description="The API did not return this run ID." action={{ label: "Back to run history", href: "/runs" }} /></Card>}
    </>
  );
}

function InfoField({ label, value }: { label: string; value: string }) {
  return <div><dt className="text-muted">{label}</dt><dd className="mt-1 break-all text-ink">{value}</dd></div>;
}

function formatDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? "—" : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}
