"use client";

import { ArrowDownToLine, Eye } from "lucide-react";
import { useState } from "react";
import { useSession } from "@/components/session-provider";
import { Button } from "@/components/ui";
import { api } from "@/lib/api";

export function SnapshotPreview({ datasetId, snapshotId }: { datasetId: string; snapshotId: string }) {
  const { canMutate } = useSession();
  const [rows, setRows] = useState<string[][] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function load(download: boolean) {
    setBusy(true);
    setError(null);
    try {
      const blob = await api.exportSnapshot(datasetId, snapshotId);
      if (download) {
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = `veriforge-${datasetId.slice(0, 8)}-${snapshotId}.csv`;
        anchor.click();
        URL.revokeObjectURL(url);
      } else {
        setRows(parsePreview(await blob.text()));
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Snapshot could not be read.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="rounded-xl border border-line">
    <div className="flex flex-wrap items-center justify-between gap-3 p-4">
      <div><h3 className="text-sm font-semibold text-ink">Verified data preview</h3>
        <p className="mt-1 text-xs text-muted">Read up to five rows from this published snapshot.</p></div>
      <div className="flex flex-wrap gap-2">
        <Button variant="secondary" className="min-h-9 px-3 text-xs" disabled={!canMutate || busy} onClick={() => void load(false)}><Eye size={15} aria-hidden="true" />Preview rows</Button>
        <Button variant="secondary" className="min-h-9 px-3 text-xs" disabled={!canMutate || busy} onClick={() => void load(true)}><ArrowDownToLine size={15} aria-hidden="true" />Export CSV</Button>
      </div>
    </div>
    {!canMutate && <p className="px-4 pb-4 text-xs text-muted">Sign in to preview or export the snapshot.</p>}
    {busy && <p className="px-4 pb-4 text-xs text-muted" role="status">Reading snapshot…</p>}
    {error && <p className="px-4 pb-4 text-sm text-danger" role="alert">{error}</p>}
    {rows && rows.length > 0 && <div className="overflow-x-auto border-t border-line" role="region" aria-label="Verified snapshot rows" tabIndex={0}>
      <table aria-label="Verified snapshot preview" className="w-full text-left text-sm">
        <thead><tr>{rows[0].map((cell, index) => <th key={index} scope="col" className="px-4 py-3">{cell}</th>)}</tr></thead>
        <tbody className="divide-y divide-line">{rows.slice(1).map((row, index) => <tr key={index}>{row.map((cell, column) => <td key={column} className="max-w-xs break-words px-4 py-3">{cell}</td>)}</tr>)}</tbody>
      </table>
    </div>}
  </section>;
}

// Read only the header and first five CSV records, including quoted newlines.
function parsePreview(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let quoted = false;
  for (let i = 0; i < text.length && rows.length < 6; i++) {
    const char = text[i];
    if (char === '"') {
      if (quoted && text[i + 1] === '"') { cell += '"'; i++; }
      else quoted = !quoted;
    } else if (char === "," && !quoted) {
      row.push(cell); cell = "";
    } else if ((char === "\n" || char === "\r") && !quoted) {
      if (char === "\r" && text[i + 1] === "\n") i++;
      row.push(cell); rows.push(row); row = []; cell = "";
    } else cell += char;
  }
  if (rows.length < 6 && (row.length || cell)) rows.push([...row, cell]);
  return rows;
}
