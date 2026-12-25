"use client";

import { FileClock, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorState, LoadingState, PageHeading } from "@/components/ui";
import { api } from "@/lib/api";
import type { AuditEvent } from "@/lib/types";

export default function AuditPage() {
  const [events, setEvents] = useState<AuditEvent[] | null>(null);
  const [cursor, setCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (next?: string) => {
    try {
      const page = await api.audit(next);
      setEvents((current) => next ? [...(current ?? []), ...page.items] : page.items);
      setCursor(page.next_cursor);
      setError(null);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Audit events unavailable.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  return (
    <>
      <PageHeading eyebrow="Operational history" title="Audit events" description="Review recorded operator and worker actions, their resource references, and outcomes." action={<Button variant="secondary" disabled={loading} onClick={() => { setLoading(true); void load(); }}><RefreshCw size={15} aria-hidden="true" />Refresh</Button>} />
      <Card>
        <CardHeader eyebrow="Audit trail" title="Recorded actions" description="Events are retrieved from the operational audit log." />
        {loading ? <LoadingState label="Loading audit events" /> : error ? <ErrorState message={error} onRetry={() => { setLoading(true); void load(); }} /> : events?.length === 0 ? <EmptyState icon={FileClock} title="No audit events recorded" description="Actions appear after the API or worker records an audit event." /> : events ? (
          <div className="divide-y divide-line">
            {events.map((event) => <article key={event.id} className="px-5 py-4 md:px-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-sm font-semibold text-ink">{event.action.replaceAll("_", " ")}</h2>
                <Badge tone={event.result === "SUCCESS" ? "good" : event.result === "FAILED" ? "danger" : "neutral"}>{event.result}</Badge>
              </div>
              <dl className="mt-3 grid gap-3 text-xs sm:grid-cols-2 xl:grid-cols-4">
                <AuditField label="Actor" value={event.actor_id} />
                <AuditField label="Resource" value={event.resource_type === "session" ? "session · identifier hidden" : `${event.resource_type} · ${event.resource_id}`} />
                <AuditField label="Correlation" value={event.correlation_id} />
                <AuditField label="Occurred" value={formatDate(event.occurred_at)} />
              </dl>
              {Object.keys(event.payload).length > 0 && <details className="mt-3"><summary className="cursor-pointer text-xs font-semibold text-accent-strong">Event details</summary><pre tabIndex={0} role="region" aria-label="Audit event payload" className="mt-2 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-subtle p-3 font-mono text-[11px] text-muted">{JSON.stringify(event.payload, null, 2)}</pre></details>}
            </article>)}
            {cursor && <div className="p-5"><Button variant="secondary" onClick={() => { setLoading(true); void load(cursor); }}>Load more events</Button></div>}
          </div>
        ) : null}
      </Card>
    </>
  );
}

function AuditField({ label, value }: { label: string; value: string }) {
  return <div><dt className="text-muted">{label}</dt><dd className="mt-1 break-all text-ink">{value}</dd></div>;
}

function formatDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? "—" : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}
