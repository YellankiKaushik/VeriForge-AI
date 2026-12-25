import Link from "next/link";

export function ForgeMark({ className = "size-9" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 40 40" fill="none" aria-hidden="true">
      <rect width="40" height="40" rx="11" fill="#185abc" />
      <path d="M8.5 12.5 16.5 28h5l-8.2-15.5H8.5Z" fill="white" />
      <path d="m19 18 3.8 3.9 8.3-10" stroke="#a8c7fa" strokeWidth="3.7" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function Brand() {
  return (
    <Link href="/" className="inline-flex shrink-0 items-center gap-3 rounded-lg" aria-label="VeriForge AI home">
      <ForgeMark />
      <span className="text-[19px] font-semibold tracking-[-0.045em] text-ink">VeriForge <span className="font-medium text-muted">AI</span></span>
    </Link>
  );
}
