"use client";

import { AlertTriangle, Clock3, RefreshCw, ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useSession } from "@/components/session-provider";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorState, LoadingState, PageHeading, SuccessNotice } from "@/components/ui";
import { ApiClientError, api } from "@/lib/api";
import type { ApprovalProposal, RepairOperation } from "@/lib/types";

export default function ApprovalsPage() {
  const { canMutate } = useSession();
  const [proposals, setProposals] = useState<ApprovalProposal[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [reasons, setReasons] = useState<Record<string, string>>({});
  const [operationDrafts, setOperationDrafts] = useState<Record<string, string>>({});

  const load = useCallback(async () => {
    try {
      const items = (await api.approvals()).items;
      setProposals(items);
      setOperationDrafts((current) => ({
        ...Object.fromEntries(items.map((item) => [item.approval_id, JSON.stringify(item.operations, null, 2)])),
        ...current,
      }));
      setError(null);
    }
    catch (cause) { setProposals(null); setError(cause instanceof Error ? cause.message : "Approval inbox unavailable."); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    const refresh = window.setInterval(() => {
      if (!busyId) void load();
    }, 5000);
    return () => { window.clearTimeout(timer); window.clearInterval(refresh); };
  }, [load, busyId]);

  async function decide(proposal: ApprovalProposal, decision: "approve" | "reject" | "edit") {
    const reason = reasons[proposal.approval_id]?.trim() ?? "";
    if (!reason) return;
    setBusyId(proposal.approval_id);
    setError(null);
    setNotice(null);
    try {
      let operations: RepairOperation[] | undefined;
      if (decision === "edit") {
        const parsed: unknown = JSON.parse(operationDrafts[proposal.approval_id] ?? "[]");
        if (!Array.isArray(parsed)) throw new Error("Edited operations must be a JSON array.");
        operations = parsed as RepairOperation[];
      }
      const result = await api.decide(
        proposal.approval_id,
        decision,
        proposal.revision,
        proposal.proposal_hash,
        reason,
        operations,
      );
      setNotice(decision === "edit" ? `Edited proposal submitted as ${result.status.toLowerCase()}. It requires a new review and approval.` : `Decision recorded as ${result.status.toLowerCase()}. The API response is authoritative.`);
      await load();
    } catch (cause) {
      if (cause instanceof ApiClientError && cause.status === 409) {
        setError("This proposal changed or became stale. The inbox was refreshed; review the current revision before deciding again.");
        await load();
      } else {
        setError(cause instanceof Error ? cause.message : "The decision could not be recorded.");
      }
    } finally {
      setBusyId(null);
    }
  }

  return (
    <>
      <PageHeading eyebrow="Human governance" title="Approval inbox" description="Review the exact proposal revision and its impact before the worker resumes. A model recommendation never authorizes publication by itself." action={<Button variant="secondary" onClick={() => { setLoading(true); void load(); }} disabled={loading}><RefreshCw size={15} aria-hidden="true" />Refresh</Button>} />
      {!canMutate && <div className="mb-5 flex items-start gap-3 rounded-xl border border-amber-300/15 bg-amber-300/[0.05] p-4 text-sm text-amber-100/85"><AlertTriangle size={17} className="mt-0.5 shrink-0" aria-hidden="true" /><p>Sign in to make an approval decision. Reading proposal data does not grant permission to approve it.</p></div>}
      {notice && <div className="mb-5"><SuccessNotice>{notice}</SuccessNotice></div>}
      {error && <Card className="mb-5"><ErrorState message={error} onRetry={() => void load()} /></Card>}
      <div className="space-y-4">
        {loading ? <Card><LoadingState label="Loading pending proposals" /></Card> : proposals?.length === 0 ? <Card><EmptyState icon={ShieldCheck} title="Approval inbox is clear" description="Pending proposals will appear here with their rule evidence, counts, revision, expiry, and candidate hash." /></Card> : proposals ? proposals.map((proposal) => {
          const busy = busyId === proposal.approval_id;
          const reason = reasons[proposal.approval_id] ?? "";
          return (
            <Card key={proposal.approval_id}>
              <CardHeader eyebrow={`Proposal revision ${proposal.revision}`} title={proposal.dataset_name ?? `Run ${proposal.run_id.slice(0, 8)}`} description={proposal.rationale} action={<Badge tone="warning">Pending review</Badge>} />
              <div className="grid gap-5 p-5 md:p-6 xl:grid-cols-[1fr_0.85fr]">
                <div>
                  <div className="grid gap-3 sm:grid-cols-3">
                    <Impact label="Affected rows" value={proposal.preview?.affected_rows} />
                    <Impact label="Before candidate" value={proposal.preview?.before_rows} />
                    <Impact label="After candidate" value={proposal.preview?.after_rows} />
                  </div>
                  <div className="mt-4 rounded-xl border border-white/[0.06] bg-slate-950/40 p-4">
                    <div className="flex items-center justify-between gap-3"><p className="text-xs font-semibold text-slate-300">Allow-listed operations</p><Badge tone="neutral">{proposal.operations.length}</Badge></div>
                    {proposal.operations.length === 0 ? <p className="mt-3 text-xs text-slate-500">No operations were returned in this proposal.</p> : <ul className="mt-3 space-y-2">{proposal.operations.map((operation, index) => <li key={`${operation.type}-${index}`} className="flex flex-wrap items-center gap-2 text-xs"><code className="rounded-md bg-cyan-200/[0.08] px-2 py-1 font-mono text-cyan-100">{operation.type}</code>{operation.column && <span className="text-slate-400">column <code className="font-mono text-slate-300">{operation.column}</code></span>}{operation.rule_id && <span className="text-slate-500">rule {operation.rule_id}</span>}</li>)}</ul>}
                  </div>
                </div>
                <div className="flex flex-col">
                  <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500"><Clock3 size={14} aria-hidden="true" /><span>Expires {formatDate(proposal.expires_at)}</span></div>
                  <p className="mt-3 break-all font-mono text-[10px] leading-5 text-slate-500">Proposal hash · {proposal.proposal_hash}</p>
                  <label htmlFor={`reason-${proposal.approval_id}`} className="mt-4 text-xs font-semibold text-slate-300">Decision reason <span className="font-normal text-slate-500">required and audited</span></label>
                  <textarea id={`reason-${proposal.approval_id}`} value={reason} onChange={(event) => setReasons((current) => ({ ...current, [proposal.approval_id]: event.target.value }))} rows={3} maxLength={500} disabled={!canMutate || busy} placeholder="Explain the evidence behind your decision" className="mt-2 w-full resize-y rounded-xl border border-white/10 bg-slate-950/70 px-3 py-2.5 text-sm text-slate-100 outline-none placeholder:text-slate-600 focus:border-cyan-200/50 focus:ring-2 focus:ring-cyan-200/10 disabled:opacity-50" />
                  <div className="mt-4 flex flex-wrap gap-2"><Button onClick={() => void decide(proposal, "approve")} disabled={!canMutate || busy || !reason.trim()}>{busy ? "Saving…" : "Approve proposal"}</Button><Button variant="danger" onClick={() => void decide(proposal, "reject")} disabled={!canMutate || busy || !reason.trim()}>Reject proposal</Button></div>
                  <details className="mt-4 rounded-xl border border-white/[0.06] bg-slate-950/40 p-3.5">
                    <summary className="cursor-pointer text-xs font-semibold text-slate-300">Edit typed operations</summary>
                    <p className="mt-2 text-[11px] leading-5 text-slate-500">Edits create a new revision for simulation and review. They never authorize execution of the edited operations.</p>
                    <textarea aria-label={`Typed operations for revision ${proposal.revision}`} value={operationDrafts[proposal.approval_id] ?? "[]"} onChange={(event) => setOperationDrafts((current) => ({ ...current, [proposal.approval_id]: event.target.value }))} rows={5} spellCheck={false} disabled={!canMutate || busy} className="mt-3 w-full resize-y rounded-lg border border-white/10 bg-slate-950 px-3 py-2 font-mono text-[11px] leading-5 text-slate-200 outline-none focus:border-cyan-200/50 disabled:opacity-50" />
                    <Button variant="secondary" className="mt-3" onClick={() => void decide(proposal, "edit")} disabled={!canMutate || busy || !reason.trim()}>{busy ? "Submitting…" : "Submit edited revision"}</Button>
                  </details>
                </div>
              </div>
            </Card>
          );
        }) : <Card><EmptyState title="Proposal data is unavailable" description="The API did not return an approval list." /></Card>}
      </div>
    </>
  );
}

function Impact({ label, value }: { label: string; value?: number }) {
  return <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3.5"><p className="text-[11px] text-slate-500">{label}</p><p className="mt-2 text-lg font-semibold text-slate-100">{value === undefined ? "Not reported" : value.toLocaleString()}</p></div>;
}

function formatDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? "unknown time" : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}
