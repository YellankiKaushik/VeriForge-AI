"use client";

import { Activity, Cpu, Database, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorState, LoadingState, PageHeading } from "@/components/ui";
import { api } from "@/lib/api";
import type { Health } from "@/lib/types";

export default function SettingsPage() {
  const [health, setHealth] = useState<Health | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    try {
      setHealth(await api.health());
      setError(null);
    }
    catch (cause) { setHealth(null); setError(cause instanceof Error ? cause.message : "Readiness is unavailable."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  return (
    <>
      <PageHeading eyebrow="System configuration" title="Settings & health" description="Inspect live readiness, worker, and provider state. Secret values are never requested or displayed on this screen." action={<Button variant="secondary" onClick={() => { setLoading(true); void load(); }} disabled={loading}><RefreshCw size={15} className={loading ? "animate-spin" : ""} aria-hidden="true" />Refresh health</Button>} />
      <div className="grid gap-5 xl:grid-cols-[1fr_0.85fr]">
        <Card>
          <CardHeader eyebrow="Readiness" title="Local service health" description="Readiness is supplied by the backend health endpoint; process-only liveness is not treated as ready." action={health && <Badge tone={health.status.toLowerCase() === "ready" ? "good" : "warning"}>{health.status}</Badge>} />
          {loading ? <LoadingState label="Checking local readiness" /> : error ? <ErrorState message={error} onRetry={() => void load()} /> : health ? <div className="divide-y divide-white/[0.05]">{Object.entries(health.dependencies ?? {}).length ? Object.entries(health.dependencies ?? {}).map(([name, detail]) => <HealthRow key={name} icon={Database} label={name} status={dependencyState(detail).status} detail={dependencyState(detail).detail} />) : <EmptyState title="Dependency details not returned" description="The API responded but did not include its dependency checks." />}<HealthRow icon={Activity} label="Background worker" status={health.worker?.status ?? "Not reported"} detail={health.worker?.heartbeat_at ? `Heartbeat ${formatDate(health.worker.heartbeat_at)}` : undefined} /><HealthRow icon={Cpu} label="Model provider" status={health.provider?.status ?? "Not reported"} detail={health.provider ? [health.provider.mode, health.provider.model].filter(Boolean).join(" · ") || undefined : undefined} /></div> : <EmptyState title="No readiness response" description="The API did not return health information." />}
        </Card>
        <div className="space-y-5">
          <Card>
            <CardHeader eyebrow="Security boundary" title="Local operator controls" description="Session mutations use the API's CSRF response token. The browser holds it in memory only." />
            <div className="space-y-3 p-5 md:p-6"><ControlRow label="Frontend bind configuration" value="127.0.0.1" /><ControlRow label="Browser API requests" value="Same-origin proxy" /><ControlRow label="Provider credentials" value="Not shown in browser" /><ControlRow label="External model calls" value="Only through configured backend provider" /></div>
          </Card>
          <Card>
            <CardHeader eyebrow="Runtime mode" title="Provider availability" description="Configured mode and completed model calls are separate facts. Run reports contain execution evidence." />
            <ProviderStatus mode={health?.provider?.mode} status={health?.provider?.status} model={health?.provider?.model} />
          </Card>
        </div>
      </div>
    </>
  );
}

function ProviderStatus({ mode, status, model }: { mode?: string; status?: string; model?: string | null }) {
  const normalizedMode = mode?.toLowerCase();
  const normalizedStatus = status?.toLowerCase();
  const rulesOnly = normalizedMode === "rules";
  const unavailable = Boolean(normalizedStatus && /unavailable|unreachable|offline|failed|error/.test(normalizedStatus));
  const notProbed = !normalizedStatus || /not probed|unknown|not checked/.test(normalizedStatus);
  const title = rulesOnly ? "Rules only" : unavailable ? "Provider unavailable" : notProbed ? "Availability not checked" : "Provider status reported";
  const description = rulesOnly
    ? "Deterministic rules are configured. Runs in this mode do not request model inference."
    : unavailable
      ? "The configured provider is reported unavailable. No successful model response is evidenced by this status."
      : notProbed
        ? "Readiness does not contact the model provider. Availability is known only after a real role call is recorded in a run report."
        : "This status does not confirm a model response. Review a run report for recorded provider outcomes.";
  const tone = rulesOnly ? "good" : unavailable ? "danger" : "warning";
  return <div className="p-5 md:p-6" aria-live="polite">
    <div className="flex flex-wrap items-center gap-2"><Badge tone={tone}>{title}</Badge>{mode && <span className="text-xs text-slate-400">Configured mode: {mode}</span>}</div>
    <p className="mt-3 text-sm leading-6 text-slate-300">{description}</p>
    {model && <p className="mt-3 break-all text-xs text-slate-500">Configured model: <span className="font-mono text-slate-300">{model}</span></p>}
    {!mode && <p className="mt-3 text-xs text-slate-500">Provider configuration has not been returned by the API.</p>}
    {!rulesOnly && <p className="mt-2 text-xs text-slate-500">No connection check or model call has been performed by this health request.</p>}
  </div>;
}

function HealthRow({ icon: Icon, label, status, detail }: { icon: typeof Database; label: string; status: string; detail?: string }) {
  const tone = ["ready", "ok", "healthy", "running"].includes(status.toLowerCase()) ? "good" : ["degraded", "stale"].includes(status.toLowerCase()) ? "warning" : "neutral";
  return <div className="flex items-center gap-3 px-5 py-4 md:px-6"><span className="grid size-9 place-items-center rounded-xl bg-white/[0.04] text-slate-400"><Icon size={16} aria-hidden="true" /></span><div className="min-w-0 flex-1"><p className="text-sm font-medium text-slate-200">{label}</p>{detail && <p className="mt-1 truncate text-xs text-slate-500">{detail}</p>}</div><Badge tone={tone}>{status}</Badge></div>;
}

function ControlRow({ label, value }: { label: string; value: string }) {
  return <div className="flex items-center justify-between gap-3 rounded-xl border border-white/[0.05] bg-white/[0.02] px-3.5 py-3"><span className="text-xs text-slate-400">{label}</span><span className="text-right text-xs font-semibold text-slate-200">{value}</span></div>;
}

function dependencyState(value: string | { status?: string; detail?: string }) {
  return typeof value === "string"
    ? { status: value, detail: undefined }
    : { status: value.status ?? "Not reported", detail: value.detail };
}

function formatDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? "—" : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}
