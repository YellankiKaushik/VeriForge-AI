"use client";

import { KeyRound } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ForgeMark } from "@/components/brand";
import { useSession } from "@/components/session-provider";
import { Button, Field } from "@/components/ui";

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

  return <div className="mx-auto flex min-h-[calc(100vh-160px)] max-w-md flex-col justify-center py-8">
    <section className="rounded-xl border border-line bg-surface p-6 sm:p-8">
      <ForgeMark className="mb-5 size-12" />
      <h1 className="text-2xl font-semibold tracking-tight text-ink">Operator sign in</h1>
      <p className="mt-2 text-sm leading-6 text-muted">Open a local session to manage sources and review proposals.</p>
      {canMutate ? <div className="mt-6 space-y-4"><p className="text-sm text-good">An operator session is active.</p><Link href="/" className="text-sm font-semibold text-accent-strong">Return to overview</Link></div> :
        <form onSubmit={submit} className="mt-6 space-y-5" aria-busy={submitting}>
          <Field label="Bootstrap secret" type="password" name="bootstrap-secret" autoComplete="current-password" value={secret} onChange={(event) => setSecret(event.target.value)} required disabled={submitting} aria-invalid={Boolean(error)} aria-describedby={error ? "secret-help secret-error" : "secret-help"} />
          <p id="secret-help" className="text-xs leading-5 text-muted">Read the secret from the local data directory. It is sent to the loopback API and is never stored in browser storage.</p>
          {error && <p id="secret-error" role="alert" className="text-sm text-danger">{error}</p>}
          {submitting && <p role="status" className="text-sm text-muted">Opening operator session…</p>}
          <Button type="submit" disabled={!secret || submitting}><KeyRound size={16} aria-hidden="true" />{submitting ? "Opening session…" : "Open operator session"}</Button>
        </form>}
    </section>
  </div>;
}
