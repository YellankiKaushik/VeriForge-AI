"use client";

import { ArrowUpRight, Database, Plus, RefreshCw } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useSession } from "@/components/session-provider";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorState, Field, LoadingState, PageHeading, SuccessNotice } from "@/components/ui";
import { api } from "@/lib/api";
import type { DatasetSummary } from "@/lib/types";

const contractTemplate = JSON.stringify(
  {
    version: 1,
    fields: [
      { name: "order_id", type: "string", nullable: false, unique: true },
      { name: "amount", type: "decimal", precision: 12, scale: 2, nullable: false, min: "0" },
    ],
    schema_policy: "strict",
    critical_rules: [],
    auto_operations: ["drop_exact_duplicates"],
  },
  null,
  2,
);

export default function DatasetsPage() {
  const { canMutate } = useSession();
  const [datasets, setDatasets] = useState<DatasetSummary[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [contractText, setContractText] = useState(contractTemplate);
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const response = await api.datasets();
      setDatasets(response.items);
      setError(null);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not load data sources.");
      setDatasets(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  async function createDataset(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      const contract = JSON.parse(contractText) as Record<string, unknown>;
      const created = await api.createDataset(name.trim(), contract);
      setNotice(`Dataset registered with contract version ${created.contract_version}.`);
      setName("");
      await load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Dataset could not be registered.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <PageHeading eyebrow="Catalog" title="Data sources" description="Register datasets, inspect their contracts, and upload source files. Raw inputs are identified by content hash and kept separate from generated candidates." action={<Button variant="secondary" onClick={() => { setLoading(true); void load(); }} disabled={loading}><RefreshCw size={15} className={loading ? "animate-spin" : ""} aria-hidden="true" /> Refresh</Button>} />
      <div className="grid gap-5 xl:grid-cols-[1fr_0.85fr]">
        <Card>
          <CardHeader eyebrow="Catalog" title="Registered datasets" description="Dataset names and contract versions from the operational API." />
          {loading ? <LoadingState label="Loading registered datasets" /> : error && datasets === null ? <ErrorState message={error} onRetry={() => void load()} /> : datasets?.length === 0 ? <EmptyState icon={Database} title="No datasets registered" description="A dataset appears here after its name and typed contract are committed by the API." /> : datasets ? (
            <div className="divide-y divide-white/[0.05]">
              {datasets.map((dataset) => (
                <Link key={dataset.dataset_id} href={`/datasets/${encodeURIComponent(dataset.dataset_id)}`} className="group flex items-center gap-4 px-5 py-4 transition hover:bg-white/[0.025] md:px-6">
                  <span className="grid size-10 shrink-0 place-items-center rounded-xl border border-cyan-200/10 bg-cyan-200/[0.05] text-cyan-100"><Database size={17} aria-hidden="true" /></span>
                  <span className="min-w-0 flex-1"><span className="block truncate text-sm font-semibold text-slate-100">{dataset.name}</span><span className="mt-1 block truncate font-mono text-[11px] text-slate-500">{dataset.dataset_id}</span></span>
                  <span className="hidden text-right sm:block"><span className="block text-xs text-slate-300">Contract v{dataset.contract_version}</span><span className="mt-1 block text-[11px] text-slate-500">{formatDate(dataset.created_at)}</span></span>
                  <Badge tone={dataset.status === "ACTIVE" ? "good" : "neutral"}>{dataset.status}</Badge>
                  <ArrowUpRight size={15} className="shrink-0 text-slate-600 group-hover:text-cyan-200" aria-hidden="true" />
                </Link>
              ))}
            </div>
          ) : <EmptyState title="Dataset response is empty" description="The API returned no dataset list." />}
        </Card>

        <Card>
          <CardHeader eyebrow="New source" title="Register a dataset" description="Contracts are versioned. Field types and required rules are validated by the backend." />
          <form onSubmit={createDataset} className="space-y-4 p-5 md:p-6">
            {!canMutate && <div className="rounded-xl border border-amber-200/10 bg-amber-200/[0.04] px-3.5 py-3 text-xs leading-5 text-amber-100/80">Sign in to enable dataset creation. The session and CSRF token remain in memory only.</div>}
            <Field label="Dataset name" name="dataset-name" placeholder="e.g. daily_sales" value={name} onChange={(event) => setName(event.target.value)} required minLength={2} maxLength={80} disabled={!canMutate || submitting} />
            <label htmlFor="contract-json" className="block text-sm font-medium text-slate-200">Contract JSON<span className="ml-2 text-xs font-normal text-slate-500">v1 typed schema</span></label>
            <textarea id="contract-json" name="contract-json" value={contractText} onChange={(event) => setContractText(event.target.value)} rows={13} spellCheck={false} disabled={!canMutate || submitting} className="w-full resize-y rounded-xl border border-white/10 bg-slate-950/70 px-3.5 py-3 font-mono text-xs leading-5 text-slate-200 outline-none focus:border-cyan-200/50 focus:ring-2 focus:ring-cyan-200/10 disabled:opacity-50" aria-describedby="contract-help" />
            <p id="contract-help" className="text-xs leading-5 text-slate-500">Only supported field types and allow-listed automatic operations are accepted. No SQL or executable expressions are part of the contract.</p>
            {error && <p className="text-sm text-rose-200" role="alert">{error}</p>}
            {notice && <SuccessNotice>{notice}</SuccessNotice>}
            <Button type="submit" disabled={!canMutate || submitting || !name.trim()}><Plus size={15} aria-hidden="true" />{submitting ? "Registering…" : "Register dataset"}</Button>
          </form>
        </Card>
      </div>
    </>
  );
}

function formatDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? "—" : new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(date);
}
