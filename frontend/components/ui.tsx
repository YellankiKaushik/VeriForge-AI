import type { LucideIcon } from "lucide-react";
import { AlertCircle, CheckCircle2, Info, LoaderCircle } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

export function Button({
  children,
  className = "",
  variant = "primary",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger";
}) {
  const variants = {
    primary: "bg-cyan-300 text-slate-950 hover:bg-cyan-200 focus-visible:ring-cyan-200",
    secondary: "border border-white/10 bg-white/[0.04] text-slate-100 hover:bg-white/[0.08]",
    ghost: "text-slate-300 hover:bg-white/[0.06] hover:text-white",
    danger: "border border-rose-400/30 bg-rose-400/10 text-rose-100 hover:bg-rose-400/20",
  };
  return (
    <button
      className={`inline-flex min-h-10 items-center justify-center gap-2 rounded-xl px-4 text-sm font-semibold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-offset-slate-950 disabled:cursor-not-allowed disabled:opacity-50 ${variants[variant]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-2xl border border-white/[0.08] bg-slate-900/75 shadow-xl shadow-black/10 ${className}`}>
      {children}
    </section>
  );
}

export function CardHeader({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-4 border-b border-white/[0.06] px-5 py-5 md:px-6">
      <div>
        {eyebrow && <p className="mb-1 text-[11px] font-bold uppercase tracking-[0.16em] text-cyan-200/75">{eyebrow}</p>}
        <h2 className="text-base font-semibold tracking-tight text-slate-50">{title}</h2>
        {description && <p className="mt-1 max-w-2xl text-sm leading-6 text-slate-400">{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function PageHeading({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow: string;
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="mb-8 flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <p className="mb-2 text-xs font-bold uppercase tracking-[0.18em] text-cyan-200/75">{eyebrow}</p>
        <h1 className="text-3xl font-semibold tracking-tight text-white md:text-[2.35rem]">{title}</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-400">{description}</p>
      </div>
      {action}
    </div>
  );
}

export function Badge({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: "neutral" | "good" | "warning" | "danger" | "cyan";
}) {
  const tones = {
    neutral: "border-slate-600/50 bg-slate-700/30 text-slate-300",
    good: "border-emerald-400/20 bg-emerald-400/10 text-emerald-200",
    warning: "border-amber-300/20 bg-amber-300/10 text-amber-100",
    danger: "border-rose-300/20 bg-rose-300/10 text-rose-100",
    cyan: "border-cyan-300/20 bg-cyan-300/10 text-cyan-100",
  };
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-1 text-[11px] font-semibold ${tones[tone]}`}>
      {children}
    </span>
  );
}

export function StatCard({
  label,
  value,
  note,
  icon: Icon,
  tone = "cyan",
}: {
  label: string;
  value: string | number;
  note: string;
  icon: LucideIcon;
  tone?: "cyan" | "green" | "amber" | "blue";
}) {
  const tones = {
    cyan: "bg-cyan-300/10 text-cyan-200",
    green: "bg-emerald-300/10 text-emerald-200",
    amber: "bg-amber-300/10 text-amber-100",
    blue: "bg-blue-300/10 text-blue-200",
  };
  return (
    <Card className="p-5">
      <div className="flex items-center justify-between">
        <p className="text-sm font-medium text-slate-400">{label}</p>
        <span className={`grid size-9 place-items-center rounded-xl ${tones[tone]}`}><Icon size={17} aria-hidden="true" /></span>
      </div>
      <p className="mt-5 text-3xl font-semibold tracking-tight text-white">{value}</p>
      <p className="mt-1 text-xs text-slate-500">{note}</p>
    </Card>
  );
}

export function EmptyState({
  icon: Icon = Info,
  title,
  description,
  action,
}: {
  icon?: LucideIcon;
  title: string;
  description: string;
  action?: { label: string; href: string };
}) {
  return (
    <div className="flex min-h-48 flex-col items-center justify-center px-6 py-10 text-center">
      <span className="mb-4 grid size-11 place-items-center rounded-2xl border border-cyan-300/15 bg-cyan-300/[0.06] text-cyan-200"><Icon size={20} aria-hidden="true" /></span>
      <h3 className="text-sm font-semibold text-slate-100">{title}</h3>
      <p className="mt-2 max-w-md text-sm leading-6 text-slate-400">{description}</p>
      {action && <Link className="mt-5 text-sm font-semibold text-cyan-200 hover:text-cyan-100" href={action.href}>{action.label} <span aria-hidden="true">→</span></Link>}
    </div>
  );
}

export function LoadingState({ label = "Loading verified LakeGuard data" }: { label?: string }) {
  return (
    <div className="flex min-h-36 items-center justify-center gap-3 text-sm text-slate-400" role="status" aria-live="polite">
      <LoaderCircle size={18} className="animate-spin text-cyan-200" aria-hidden="true" />
      {label}
    </div>
  );
}

export function ErrorState({
  title = "LakeGuard data is unavailable",
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="m-5 rounded-xl border border-rose-300/15 bg-rose-300/[0.05] p-4" role="alert">
      <div className="flex items-start gap-3">
        <AlertCircle size={18} className="mt-0.5 shrink-0 text-rose-200" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold text-rose-100">{title}</p>
          <p className="mt-1 text-sm leading-6 text-slate-300">{message}</p>
          {onRetry && <button className="mt-3 text-xs font-bold text-rose-100 underline decoration-rose-300/40 underline-offset-4" onClick={onRetry}>Try again</button>}
        </div>
      </div>
    </div>
  );
}

export function SuccessNotice({ children }: { children: ReactNode }) {
  return (
    <p className="flex items-start gap-2 rounded-xl border border-emerald-300/15 bg-emerald-300/[0.05] px-4 py-3 text-sm text-emerald-100" role="status">
      <CheckCircle2 className="mt-0.5 shrink-0" size={17} aria-hidden="true" />{children}
    </p>
  );
}

export function Field({
  label,
  hint,
  ...props
}: React.InputHTMLAttributes<HTMLInputElement> & { label: string; hint?: string }) {
  const id = props.id ?? props.name ?? label.toLowerCase().replaceAll(" ", "-");
  return (
    <label htmlFor={id} className="block text-sm font-medium text-slate-200">
      {label}
      {hint && <span className="ml-2 text-xs font-normal text-slate-500">{hint}</span>}
      <input
        {...props}
        id={id}
        className={`mt-2 min-h-11 w-full rounded-xl border border-white/10 bg-slate-950/60 px-3.5 text-sm text-slate-100 outline-none placeholder:text-slate-600 focus:border-cyan-200/50 focus:ring-2 focus:ring-cyan-200/10 disabled:opacity-50 ${props.className ?? ""}`}
      />
    </label>
  );
}

export function SelectField({
  label,
  children,
  ...props
}: React.SelectHTMLAttributes<HTMLSelectElement> & { label: string; children: ReactNode }) {
  const id = props.id ?? props.name ?? label.toLowerCase().replaceAll(" ", "-");
  return (
    <label htmlFor={id} className="block text-sm font-medium text-slate-200">
      {label}
      <select
        {...props}
        id={id}
        className={`mt-2 min-h-11 w-full rounded-xl border border-white/10 bg-slate-950/60 px-3.5 text-sm text-slate-100 outline-none focus:border-cyan-200/50 focus:ring-2 focus:ring-cyan-200/10 disabled:opacity-50 ${props.className ?? ""}`}
      >
        {children}
      </select>
    </label>
  );
}

export function Mono({ children }: { children: ReactNode }) {
  return <code className="rounded bg-white/[0.05] px-1.5 py-0.5 font-mono text-[11px] text-slate-300">{children}</code>;
}
