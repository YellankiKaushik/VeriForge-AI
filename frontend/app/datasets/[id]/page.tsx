"use client";

import { ArrowLeft, Clock3, Database, FileUp, History, Play, RefreshCw } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { useSession } from "@/components/session-provider";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorState, Field, LoadingState, PageHeading, SuccessNotice } from "@/components/ui";
import { api } from "@/lib/api";
import type { DatasetDetail, SnapshotSummary } from "@/lib/types";

export default function DatasetDetailPage() {
  const params = useParams<{ id: string }>();
  const datasetId = params.id;
  const { canMutate } = useSession();
  const fileInput = useRef<HTMLInputElement>(null);
  const [dataset, setDataset] = useState<DatasetDetail | null>(null);
  const [snapshots, setSnapshots] = useState<SnapshotSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [scheduleEnabled, setScheduleEnabled] = useState(false);
  const [interval, setInterval] = useState(3600);

  const load = useCallback(async () => {
    try {
      const [detail, snapshotPage] = await Promise.all([api.dataset(datasetId), api.snapshots(datasetId)]);
      setDataset(detail);
      setSnapshots(snapshotPage.items);
      setScheduleEnabled(detail.schedule?.enabled ?? false);
      setInterval(detail.schedule?.interval_seconds ?? 3600);
      setError(null);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Dataset could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, [datasetId]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  async function uploadAndRun() {
    if (!file) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      if (file.size <= 0 || file.size > 25 * 1024 * 1024) {
        throw new Error("Choose a non-empty file no larger than 25 MiB.");
      }
      const extension = file.name.toLowerCase().split(".").pop();
      if (extension !== "csv" && extension !== "json") throw new Error("Choose a CSV or JSON file.");
      const upload = await api.upload(datasetId, file);
      const run = await api.startRun(datasetId, upload.upload_id, dataset?.contract_version ?? 1);
      setNotice(`Upload ${upload.sha256.slice(0, 12)}… was recorded. Run ${run.run_id} is ${run.status.toLowerCase()}.`);
      setFile(null);
      if (fileInput.current) fileInput.current.value = "";
      await load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Upload or run admission failed.");
    } finally {
      setBusy(false);
    }
  }

  async function saveSchedule() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const result = await api.schedule(datasetId, scheduleEnabled, interval);
      setNotice(result.enabled ? `Schedule enabled for every ${result.interval_seconds} seconds.` : "Schedule disabled.");
      await load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Schedule change failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Link href="/datasets" className="mb-5 inline-flex items-center gap-2 text-xs font-semibold text-muted hover:text-accent-strong"><ArrowLeft size={14} aria-hidden="true" /> All data sources</Link>
      {!dataset && <PageHeading eyebrow="Data sources" title="Dataset detail" description="Inspect the selected source and its recorded history." />}
      {loading ? <Card><LoadingState label="Loading dataset and snapshot state" /></Card> : error && !dataset ? <Card><ErrorState message={error} onRetry={() => void load()} /></Card> : dataset ? (
        <>
          <PageHeading eyebrow="Dataset detail" title={dataset.name} description="Contract, ingestion actions, scheduled work, and verified table history for this registered source." action={<Badge tone={dataset.status === "ACTIVE" ? "good" : "neutral"}>{dataset.status}</Badge>} />
          {error && <Card className="mb-5"><ErrorState title="Some data could not be loaded" message={error} onRetry={() => void load()} /></Card>}
          <div className="grid gap-5 xl:grid-cols-[1.2fr_0.8fr]">
            <div className="space-y-5">
              <Card>
                <CardHeader eyebrow="Ingestion" title="Upload a source file" description="CSV and flat JSON are accepted. The backend streams and hashes raw bytes before admitting a run." />
                <div className="space-y-4 p-5 md:p-6">
                  {!canMutate && <p className="rounded-xl border border-warning bg-warning-soft px-3.5 py-3 text-xs leading-5 text-warning">Sign in to enable upload and run actions. This screen does not retain your CSRF token after reload.</p>}
                  <label htmlFor="source-file" className="flex min-h-32 cursor-pointer flex-col items-center justify-center rounded-2xl border border-dashed border-accent-soft bg-accent-soft px-4 text-center transition hover:border-accent-soft hover:bg-accent-soft has-[:disabled]:cursor-not-allowed has-[:disabled]:opacity-50 has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-accent-strong">
                    <span className="mb-2 grid size-9 place-items-center rounded-xl bg-accent-soft text-accent-strong"><FileUp size={17} aria-hidden="true" /></span>
                    <span className="text-sm font-semibold text-ink">{file ? file.name : "Choose a CSV or JSON file"}</span>
                    <span id="source-file-help" className="mt-1 text-xs text-muted">Maximum 25 MiB · source bytes remain immutable</span>
                    <input ref={fileInput} id="source-file" type="file" accept=".csv,.json,text/csv,application/json" aria-label="Choose a CSV or JSON file" aria-describedby="source-file-help" className="sr-only" disabled={!canMutate || busy} onChange={(event) => setFile(event.target.files?.[0] ?? null)} />
                  </label>
                  <div className="flex flex-wrap items-center gap-3"><Button onClick={() => void uploadAndRun()} disabled={!canMutate || busy || !file}><Play size={15} aria-hidden="true" />{busy ? "Submitting…" : "Upload and queue run"}</Button><Button variant="secondary" onClick={() => { setLoading(true); void load(); }} disabled={busy || loading}><RefreshCw size={15} aria-hidden="true" />Refresh</Button></div>
                  {busy && <p role="status" className="text-sm text-muted">Updating dataset state…</p>}
                  <p className="text-xs leading-5 text-muted">The API must accept the upload and queue the run. This page never reports a run as successful before the API confirms it.</p>
                </div>
              </Card>

              <Card>
                <CardHeader eyebrow="Lakehouse" title="Verified snapshots" description="Snapshot IDs are kept as strings and come from real catalog scans." action={<Link href={`/lakehouse?dataset=${encodeURIComponent(datasetId)}`} className="text-xs font-semibold text-accent-strong hover:text-accent-strong">Explore <span aria-hidden="true">→</span></Link>} />
                {snapshots.length === 0 ? <EmptyState icon={History} title="No verified snapshots" description="Snapshots appear after a validated candidate passes governance and publication reconciliation." /> : <div className="divide-y divide-line">{snapshots.map((snapshot) => <div key={snapshot.snapshot_id} className="flex flex-wrap items-center gap-3 px-5 py-4 md:px-6"><span className="grid size-9 place-items-center rounded-xl bg-accent-soft text-accent-strong"><Database size={16} aria-hidden="true" /></span><div className="min-w-0 flex-1"><p className="truncate font-mono text-xs text-ink">{snapshot.snapshot_id}</p><p className="mt-1 text-[11px] text-muted">{formatDate(snapshot.committed_at)}</p></div><Badge tone="neutral">{snapshot.row_count === undefined || snapshot.row_count === null ? "Count pending" : `${snapshot.row_count.toLocaleString()} rows`}</Badge></div>)}</div>}
              </Card>
            </div>

            <div className="space-y-5">
              <Card>
                <CardHeader eyebrow="Contract" title={`Version ${dataset.contract_version}`} description="The active contract returned by the API." />
                <pre tabIndex={0} role="region" aria-label="Active dataset contract" className="max-h-[360px] overflow-auto whitespace-pre-wrap break-words p-5 font-mono text-[11px] leading-5 text-ink md:p-6">{JSON.stringify(dataset.contract, null, 2)}</pre>
              </Card>
              <Card>
                <CardHeader eyebrow="Schedule" title="Recurring ingestion" description="Schedule changes are sent to the persistent API queue." />
                <div className="space-y-4 p-5 md:p-6">
                  <label className="flex items-center justify-between gap-4 text-sm text-ink"><span>Enable schedule</span><input type="checkbox" checked={scheduleEnabled} onChange={(event) => setScheduleEnabled(event.target.checked)} disabled={!canMutate || busy} className="size-5 accent-accent-strong" /></label>
                  <Field label="Interval in seconds" type="number" min={60} step={60} value={interval} onChange={(event) => setInterval(Number(event.target.value))} disabled={!canMutate || busy} />
                  <Button variant="secondary" onClick={() => void saveSchedule()} disabled={!canMutate || busy}><Clock3 size={15} aria-hidden="true" />Save schedule</Button>
                </div>
              </Card>
              {notice && <SuccessNotice>{notice}</SuccessNotice>}
            </div>
          </div>
        </>
      ) : <Card><EmptyState icon={Database} title="Dataset not found" description="The API did not return this dataset. Check the ID or return to the data source list." action={{ label: "Back to data sources", href: "/datasets" }} /></Card>}
    </>
  );
}

function formatDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? "—" : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}
