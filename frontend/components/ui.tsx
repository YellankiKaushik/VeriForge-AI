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
    primary: "bg-accent-strong text-white hover:bg-[#174ea6] focus-visible:ring-accent-strong",
    secondary: "border border-line bg-surface text-accent-strong hover:bg-subtle",
    ghost: "text-accent-strong hover:bg-subtle",
    danger: "border border-danger bg-danger-soft text-danger hover:bg-danger-soft",
  };
  return (
    <button
      className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-full px-5 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${variants[variant]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <section className={`min-w-0 rounded-xl border border-line bg-surface ${className}`}>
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
    <div data-section={eyebrow} className="flex items-start justify-between gap-3 border-b border-line px-5 py-4 md:px-6">
      <div className="min-w-0">
        {eyebrow?.startsWith("Proposal revision") && <p className="mb-1 text-xs font-semibold text-accent-strong">{eyebrow}</p>}
        <h2 className="text-base font-semibold tracking-tight text-ink">{title}</h2>
        {description && <p className="mt-1 max-w-2xl text-sm leading-6 text-muted">{description}</p>}
      </div>
      {action && <div className="shrink-0">{action}</div>}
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
    <div data-section={eyebrow} className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 className="text-2xl font-semibold tracking-[-0.025em] text-ink">{title}</h1>
        <p className="mt-1 max-w-3xl text-sm leading-6 text-muted">{description}</p>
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
    neutral: "border-line bg-subtle text-ink",
    good: "border-good bg-good-soft text-good",
    warning: "border-warning bg-warning-soft text-warning",
    danger: "border-danger bg-danger-soft text-danger",
    cyan: "border-accent-soft bg-accent-soft text-accent-strong",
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
    cyan: "bg-accent-soft text-accent-strong",
    green: "bg-good-soft text-good",
    amber: "bg-warning-soft text-warning",
    blue: "bg-accent-soft text-accent-strong",
  };
  return (
    <div className="min-w-0 p-4 sm:p-5">
      <div className="flex items-center justify-between">
        <p className="text-sm font-medium text-muted">{label}</p>
        <span className={`grid size-9 place-items-center rounded-xl ${tones[tone]}`}><Icon size={17} aria-hidden="true" /></span>
      </div>
      <p className="mt-5 text-3xl font-semibold tracking-tight text-ink">{value}</p>
      <p className="mt-1 text-xs text-muted">{note}</p>
    </div>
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
      <span className="mb-4 grid size-11 place-items-center rounded-2xl border border-accent-soft bg-accent-soft text-accent-strong"><Icon size={20} aria-hidden="true" /></span>
      <h3 className="text-sm font-semibold text-ink">{title}</h3>
      <p className="mt-2 max-w-md text-sm leading-6 text-muted">{description}</p>
      {action && <Link className="mt-5 text-sm font-semibold text-accent-strong hover:text-accent-strong" href={action.href}>{action.label} <span aria-hidden="true">→</span></Link>}
    </div>
  );
}

export function LoadingState({ label = "Loading verified VeriForge data" }: { label?: string }) {
  return (
    <div className="flex min-h-36 items-center justify-center gap-3 text-sm text-muted" role="status" aria-live="polite">
      <LoaderCircle size={18} className="animate-spin text-accent-strong" aria-hidden="true" />
      {label}
    </div>
  );
}

export function ErrorState({
  title = "VeriForge data is unavailable",
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="m-5 rounded-xl border border-danger bg-danger-soft p-4" role="alert">
      <div className="flex items-start gap-3">
        <AlertCircle size={18} className="mt-0.5 shrink-0 text-danger" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold text-danger">{title}</p>
          <p className="mt-1 text-sm leading-6 text-ink">{message}</p>
          {onRetry && <button className="mt-3 text-xs font-bold text-danger underline decoration-danger underline-offset-4" onClick={onRetry}>Try again</button>}
        </div>
      </div>
    </div>
  );
}

export function SuccessNotice({ children }: { children: ReactNode }) {
  return (
    <p className="flex items-start gap-2 rounded-xl border border-good bg-good-soft px-4 py-3 text-sm text-good" role="status">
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
    <label htmlFor={id} className="block text-sm font-medium text-ink">
      {label}
      {hint && <span className="ml-2 text-xs font-normal text-muted">{hint}</span>}
      <input
        {...props}
        id={id}
        className={`mt-2 min-h-11 w-full rounded-lg border border-line bg-surface px-3.5 text-sm text-ink outline-none placeholder:text-muted focus:border-accent-strong focus:ring-2 focus:ring-accent-soft disabled:opacity-50 ${props.className ?? ""}`}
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
    <label htmlFor={id} className="block text-sm font-medium text-ink">
      {label}
      <select
        {...props}
        id={id}
        className={`mt-2 min-h-11 w-full rounded-lg border border-line bg-surface px-3.5 text-sm text-ink outline-none focus:border-accent-strong focus:ring-2 focus:ring-accent-soft disabled:opacity-50 ${props.className ?? ""}`}
      >
        {children}
      </select>
    </label>
  );
}

export function Mono({ children }: { children: ReactNode }) {
  return <code className="rounded bg-subtle px-1.5 py-0.5 font-mono text-[11px] text-ink">{children}</code>;
}
