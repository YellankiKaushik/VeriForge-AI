"use client";

import { ArrowDownToLine, GitCompareArrows, Layers3, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useSession } from "@/components/session-provider";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorState, LoadingState, PageHeading, SelectField, SuccessNotice } from "@/components/ui";
import { api } from "@/lib/api";
import type { DatasetSummary, GoldHistory, SnapshotComparison, SnapshotSummary } from "@/lib/types";

export default function LakehousePage() {
  const { canMutate } = useSession();
  const selectedIdRef = useRef("");
  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [datasetId, setDatasetId] = useState("");
  const [snapshots, setSnapshots] = useState<SnapshotSummary[]>([]);
  const [gold, setGold] = useState<GoldHistory | null>(null);
  const [fromId, setFromId] = useState("");
  const [toId, setToId] = useState("");
  const [comparison, setComparison] = useState<SnapshotComparison | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async (selectedId?: string) => {
    try {
      const datasetPage = await api.datasets();
      const nextDatasets = datasetPage.items;
      setDatasets(nextDatasets);
      const chosen = selectedId || selectedIdRef.current || nextDatasets[0]?.dataset_id || "";
      selectedIdRef.current = chosen;
      setDatasetId(chosen);
      setError(null);
      if (!chosen) {
        setSnapshots([]);
        setGold(null);
        return;
      }
      const [page, goldPage] = await Promise.all([api.snapshots(chosen), api.gold(chosen)]);
      setSnapshots(page.items);
      setGold(goldPage);
      setFromId((current) => current && page.items.some((item) => item.snapshot_id === current) ? current : page.items.at(-1)?.snapshot_id ?? "");
      setToId((current) => current && page.items.some((item) => item.snapshot_id === current) ? current : page.items[0]?.snapshot_id ?? "");
      setComparison(null);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Lakehouse state unavailable.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  async function compare() {
    if (!datasetId || !fromId || !toId || fromId === toId) return;
    setBusy(true);
    setError(null);
    setComparison(null);
    try { setComparison(await api.compare(datasetId, fromId, toId)); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Snapshot comparison failed."); }
    finally { setBusy(false); }
  }

  async function exportSnapshot(snapshotId: string) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const blob = await api.exportSnapshot(datasetId, snapshotId);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `lakeguard-${datasetId.slice(0, 8)}-${snapshotId}.csv`;
      anchor.click();
      URL.revokeObjectURL(url);
      setNotice(`Exported snapshot ${snapshotId}.`);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Snapshot export failed."); }
    finally { setBusy(false); }
  }

  return (
    <>
      <PageHeading eyebrow="Apache Iceberg" title="Lakehouse explorer" description="Inspect actual catalog snapshots, compare verified row counts, and export from a selected historical snapshot." action={<Button variant="secondary" onClick={() => { setLoading(true); void load(datasetId); }} disabled={loading}><RefreshCw size={15} aria-hidden="true" />Refresh catalog</Button>} />
      <Card className="mb-5"><div className="grid gap-4 p-5 md:grid-cols-[minmax(0,1fr)_auto] md:items-end md:p-6"><SelectField label="Dataset" value={datasetId} onChange={(event) => { selectedIdRef.current = event.target.value; setLoading(true); void load(event.target.value); }} disabled={loading || datasets.length === 0}><option value="">Select a dataset</option>{datasets.map((dataset) => <option key={dataset.dataset_id} value={dataset.dataset_id}>{dataset.name}</option>)}</SelectField><Badge tone="cyan">Catalog-backed history</Badge></div></Card>
      {notice && <div className="mb-5"><SuccessNotice>{notice}</SuccessNotice></div>}
      {error && <Card className="mb-5"><ErrorState message={error} onRetry={() => void load(datasetId)} /></Card>}
      <div className="grid gap-5 xl:grid-cols-[1.1fr_0.9fr]">
        <Card>
          <CardHeader eyebrow="Snapshot history" title="Committed versions" description="Only catalog snapshots verified by the backend are shown. Snapshot IDs remain decimal strings." action={<Badge tone="neutral">{loading ? "Loading" : `${snapshots.length} snapshots`}</Badge>} />
          {loading ? <LoadingState label="Reading catalog snapshot history" /> : datasets.length === 0 ? <EmptyState icon={Layers3} title="No datasets in the catalog" description="Register a dataset before viewing Iceberg history." /> : snapshots.length === 0 ? <EmptyState icon={Layers3} title="No committed snapshots" description="A snapshot appears here only after a candidate is validated, approved when required, and reconciled against the real catalog." /> : <div className="divide-y divide-white/[0.05]">{snapshots.map((snapshot) => <div key={snapshot.snapshot_id} className="flex flex-wrap items-center gap-3 px-5 py-4 md:px-6"><span className="grid size-9 place-items-center rounded-xl bg-cyan-200/[0.07] text-cyan-100"><Layers3 size={16} aria-hidden="true" /></span><div className="min-w-0 flex-1"><p className="break-all font-mono text-xs text-slate-200">{snapshot.snapshot_id}</p><p className="mt-1 text-[11px] text-slate-500">{formatDate(snapshot.committed_at)}{snapshot.operation ? ` · ${snapshot.operation}` : ""}</p>{snapshot.candidate_hash && <p className="mt-1 truncate font-mono text-[10px] text-slate-600">candidate {snapshot.candidate_hash}</p>}</div><Badge tone="neutral">{snapshot.row_count === undefined || snapshot.row_count === null ? "Count pending" : `${snapshot.row_count.toLocaleString()} rows`}</Badge><Button variant="ghost" className="min-h-9 px-3 text-xs" onClick={() => void exportSnapshot(snapshot.snapshot_id)} disabled={!canMutate || busy}><ArrowDownToLine size={14} aria-hidden="true" />Export</Button></div>)}</div>}
        </Card>
        <Card>
          <CardHeader eyebrow="Comparison" title="Compare two versions" description="Counts are returned from historical scans; no Parquet file listing is treated as a table." />
          {snapshots.length < 2 ? <EmptyState icon={GitCompareArrows} title="Two snapshots are needed" description="Comparison becomes available after at least two verified versions exist for this dataset." /> : <div className="space-y-4 p-5 md:p-6"><SelectField label="From snapshot" value={fromId} onChange={(event) => setFromId(event.target.value)}>{snapshots.map((snapshot) => <option key={snapshot.snapshot_id} value={snapshot.snapshot_id}>{snapshot.snapshot_id} · {formatDate(snapshot.committed_at)}</option>)}</SelectField><SelectField label="To snapshot" value={toId} onChange={(event) => setToId(event.target.value)}>{snapshots.map((snapshot) => <option key={snapshot.snapshot_id} value={snapshot.snapshot_id}>{snapshot.snapshot_id} · {formatDate(snapshot.committed_at)}</option>)}</SelectField><Button onClick={() => void compare()} disabled={busy || !datasetId || !fromId || !toId || fromId === toId}><GitCompareArrows size={15} aria-hidden="true" />{busy ? "Comparing…" : "Compare snapshots"}</Button>{comparison && <div className="grid grid-cols-2 gap-3 border-t border-white/[0.06] pt-4"><CompareValue label="From rows" value={comparison.from_rows} /><CompareValue label="To rows" value={comparison.to_rows} /><CompareValue label="Delta" value={comparison.delta} /><div className="col-span-2 text-[11px] text-slate-500">Mode · {comparison.comparison_mode}</div></div>}{!canMutate && <p className="text-xs text-slate-500">Sign in to export a snapshot. Comparison is read-only.</p>}</div>}
        </Card>
      </div>
      <Card className="mt-5">
        <CardHeader eyebrow="Gold layer" title="Sales aggregates" description="Physical Iceberg snapshots derived from verified Silver versions." />
        {loading ? <LoadingState label="Reading Gold lineage" /> : !gold?.items.length ? <EmptyState icon={Layers3} title="No Gold snapshots" description="Sales datasets produce a Gold snapshot after verified Silver publication." /> : <>
          <p className="break-all px-5 pb-3 font-mono text-xs text-slate-400 md:px-6">{gold.table_identifier}</p>
          <div className="divide-y divide-white/[0.05]">{gold.items.map((item) => <div key={item.snapshot_id} className="flex flex-wrap items-center gap-3 px-5 py-4 md:px-6">
            <div className="min-w-0 flex-1"><p className="break-all font-mono text-xs text-slate-200">Gold {item.snapshot_id}</p><p className="mt-1 break-all font-mono text-xs text-slate-400">Silver {item.source_silver_snapshot_id}</p></div>
            <Badge tone="neutral">{item.order_count.toLocaleString()} orders</Badge><Badge tone="cyan">Total {item.total_amount}</Badge>{item.is_current && <Badge tone="cyan">Current</Badge>}
          </div>)}</div>
        </>}
      </Card>
    </>
  );
}

function CompareValue({ label, value }: { label: string; value: number }) {
  return <div className="rounded-xl border border-white/[0.06] bg-white/[0.025] p-3"><p className="text-[11px] text-slate-500">{label}</p><p className="mt-1 text-lg font-semibold text-slate-100">{value.toLocaleString()}</p></div>;
}

function formatDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? "—" : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}
