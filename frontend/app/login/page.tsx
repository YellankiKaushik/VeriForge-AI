"use client";

import { KeyRound, ShieldCheck, Waves } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useSession } from "@/components/session-provider";
import { Button, Card, Field } from "@/components/ui";

export default function LoginPage() {
  const router = useRouter();
  const { login, canMutate } = useSession();
  const [secret, setSecret] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await login(secret);
      setSecret("");
      router.replace("/");
    } catch {
      setError("The operator session could not be opened. Check the bootstrap secret and local API status.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto grid min-h-[calc(100vh-160px)] max-w-4xl items-center gap-8 lg:grid-cols-[0.9fr_1fr]">
      <div className="hidden lg:block"><span className="grid size-14 place-items-center rounded-2xl bg-gradient-to-br from-cyan-200 to-teal-400 text-slate-950"><Waves size={24} aria-hidden="true" /></span><p className="mt-6 text-xs font-bold uppercase tracking-[0.18em] text-cyan-200/75">Operator access</p><h1 className="mt-3 text-3xl font-semibold tracking-tight text-white">Human decisions stay human.</h1><p className="mt-3 max-w-sm text-sm leading-7 text-slate-400">Sign in to manage sources, schedule work, and review proposals. Agent output cannot authorize a publication.</p></div>
      <Card className="p-6 sm:p-8">
        <div className="mb-7 flex items-center gap-3"><span className="grid size-10 place-items-center rounded-xl bg-cyan-200/[0.08] text-cyan-100"><ShieldCheck size={19} aria-hidden="true" /></span><div><h2 className="text-lg font-semibold text-white">Operator sign in</h2><p className="mt-1 text-xs text-slate-500">Local bootstrap secret · session token is an HttpOnly cookie</p></div></div>
        {canMutate ? <div className="space-y-4"><p className="text-sm text-emerald-100">An operator session is active in this page lifetime.</p><Link href="/" className="text-xs font-semibold text-cyan-200">Return to overview →</Link></div> : <form onSubmit={submit} className="space-y-5"><Field label="Bootstrap secret" type="password" name="bootstrap-secret" autoComplete="current-password" value={secret} onChange={(event) => setSecret(event.target.value)} required disabled={submitting} hint="Read from the local data directory" /><p className="text-xs leading-5 text-slate-500">The secret is sent only to the loopback API and is not placed in the URL, browser storage, or application bundle.</p>{error && <p role="alert" className="text-sm text-rose-200">{error}</p>}<Button type="submit" disabled={!secret || submitting}><KeyRound size={15} aria-hidden="true" />{submitting ? "Opening session…" : "Open operator session"}</Button></form>}
      </Card>
    </div>
  );
}
