"use client";

import {
  Activity,
  Bot,
  Boxes,
  CircleHelp,
  Database,
  FileClock,
  LayoutDashboard,
  LockKeyhole,
  Settings2,
  ShieldCheck,
  Waves,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useSession } from "@/components/session-provider";
import { Badge, Button } from "@/components/ui";

const sections = [
  {
    label: "WORKSPACE",
    links: [
      { href: "/", label: "Overview", icon: LayoutDashboard },
      { href: "/datasets", label: "Data sources", icon: Database },
      { href: "/runs", label: "Pipeline runs", icon: Activity },
      { href: "/quality", label: "Data quality", icon: Waves },
      { href: "/agents", label: "Agent operations", icon: Bot },
      { href: "/approvals", label: "Approval inbox", icon: ShieldCheck },
    ],
  },
  {
    label: "PLATFORM",
    links: [
      { href: "/lakehouse", label: "Lakehouse", icon: Boxes },
      { href: "/audit", label: "Audit events", icon: FileClock },
      { href: "/settings", label: "Settings", icon: Settings2 },
    ],
  },
];

function isActive(pathname: string, href: string) {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);
  const mobileMenu = useRef<HTMLElement>(null);
  useEffect(() => {
    if (!menuOpen) return;
    const menu = mobileMenu.current;
    const trigger = menuButton.current;
    menu?.querySelector<HTMLButtonElement>("button")?.focus();
    function handleKey(event: KeyboardEvent) {
      if (event.key === "Escape") setMenuOpen(false);
      if (event.key !== "Tab" || !menu) return;
      const elements = Array.from(menu.querySelectorAll<HTMLElement>("a[href], button:not([disabled])"));
      const first = elements[0];
      const last = elements.at(-1);
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
    }
    document.addEventListener("keydown", handleKey);
    return () => { document.removeEventListener("keydown", handleKey); trigger?.focus(); };
  }, [menuOpen]);
  const [sessionError, setSessionError] = useState<string | null>(null);
  const { canMutate, logout } = useSession();
  async function signOut() {
    setSessionError(null);
    try {
      await logout();
    } catch {
      setSessionError("The API did not confirm sign out. The session may still be active.");
    }
  }
  const navigation = (
    <nav aria-label="Primary" className="space-y-7">
      {sections.map((section) => (
        <div key={section.label}>
          <p className="mb-2 px-3 text-[10px] font-bold tracking-[0.18em] text-slate-600">{section.label}</p>
          <ul className="space-y-1">
            {section.links.map(({ href, label, icon: Icon }) => {
              const active = isActive(pathname, href);
              return (
                <li key={href}>
                  <Link
                    href={href}
                    aria-current={active ? "page" : undefined}
                    onClick={() => setMenuOpen(false)}
                    className={`group flex min-h-10 items-center gap-3 rounded-xl px-3 text-sm font-medium transition ${active ? "bg-cyan-300/[0.09] text-cyan-100" : "text-slate-400 hover:bg-white/[0.04] hover:text-slate-100"}`}
                  >
                    <Icon size={17} className={active ? "text-cyan-200" : "text-slate-500 group-hover:text-slate-300"} aria-hidden="true" />
                    {label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );

  return (
    <div className="min-h-screen bg-[#070d17] text-slate-100">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-[252px] flex-col border-r border-white/[0.06] bg-[#09111d] px-4 py-5 lg:flex">
        <Brand />
        <div className="mt-9 flex-1">{navigation}</div>
        <div className="rounded-2xl border border-white/[0.06] bg-white/[0.025] p-4">
          <div className="flex items-center gap-2"><span className="size-1.5 rounded-full bg-cyan-200" /><span className="text-xs font-semibold text-slate-300">Local workspace</span></div>
          <p className="mt-2 text-[11px] leading-5 text-slate-500">LakeGuard runs on this machine. Provider and worker state are read from the API.</p>
        </div>
      </aside>

      {menuOpen && <button className="fixed inset-0 z-30 bg-black/60 lg:hidden" aria-hidden="true" tabIndex={-1} onClick={() => setMenuOpen(false)} />}
      {menuOpen && <aside ref={mobileMenu} role="dialog" aria-modal="true" aria-label="Navigation" className="fixed inset-y-0 left-0 z-40 flex w-[270px] flex-col border-r border-white/[0.06] bg-[#09111d] px-4 py-5 lg:hidden">
        <button className="mb-3 self-end rounded-lg px-3 py-2 text-sm text-slate-200 focus-visible:ring-2 focus-visible:ring-cyan-200" onClick={() => setMenuOpen(false)}>Close navigation</button>
        <Brand />
        <div className="mt-9 flex-1">{navigation}</div>
      </aside>}

      <div className="lg:pl-[252px]">
        <header className="sticky top-0 z-20 border-b border-white/[0.06] bg-[#070d17]/90 backdrop-blur-xl">
          <div className="mx-auto flex h-[68px] max-w-[1440px] items-center justify-between gap-4 px-4 sm:px-7 xl:px-10">
            <div className="flex min-w-0 items-center gap-3">
              <button ref={menuButton} className="grid size-9 place-items-center rounded-xl border border-white/10 text-slate-300 focus-visible:ring-2 focus-visible:ring-cyan-200 lg:hidden" aria-label="Open navigation" aria-expanded={menuOpen} onClick={() => setMenuOpen(true)}><Waves size={17} aria-hidden="true" /></button>
              <div className="hidden items-center gap-2 text-xs text-slate-500 sm:flex"><span>Workspace</span><span aria-hidden="true">/</span><span className="truncate text-slate-300">{titleFor(pathname)}</span></div>
              <span className="sm:hidden text-sm font-semibold text-slate-200">{titleFor(pathname)}</span>
            </div>
            <div className="flex items-center gap-2.5">
              <Badge tone="cyan">LOCAL ONLY</Badge>
              {canMutate ? (
                <Button variant="ghost" className="min-h-9 px-2.5 text-xs" onClick={() => void signOut()}><LockKeyhole size={14} aria-hidden="true" /> Sign out</Button>
              ) : (
                <Link href="/login" className="inline-flex min-h-9 items-center gap-2 rounded-xl border border-white/10 px-3 text-xs font-semibold text-slate-300 hover:bg-white/[0.05]"><LockKeyhole size={14} aria-hidden="true" /> Operator sign in</Link>
              )}
              <Link href="/settings" aria-label="Settings and help" className="grid size-9 place-items-center rounded-xl border border-white/[0.08] text-slate-400 hover:text-slate-100"><CircleHelp size={17} aria-hidden="true" /></Link>
            </div>
          </div>
        </header>
        {sessionError && <div className="mx-auto max-w-[1440px] px-4 pt-4 sm:px-7 xl:px-10"><p className="rounded-xl border border-rose-300/15 bg-rose-300/[0.05] px-4 py-3 text-sm text-rose-100" role="alert">{sessionError}</p></div>}
        <main id="main-content" className="mx-auto min-h-[calc(100vh-68px)] max-w-[1440px] px-4 py-8 sm:px-7 xl:px-10">{children}</main>
        <footer className="border-t border-white/[0.05] px-4 py-4 text-center text-[11px] text-slate-600 lg:ml-0">LakeGuard AI · local-first data reliability · no cloud connection unless explicitly configured</footer>
      </div>
    </div>
  );
}

function Brand() {
  return (
    <Link href="/" className="flex items-center gap-3 rounded-xl outline-none focus-visible:ring-2 focus-visible:ring-cyan-200">
      <span className="grid size-10 place-items-center rounded-[14px] bg-gradient-to-br from-cyan-200 to-teal-400 text-slate-950 shadow-lg shadow-cyan-900/20"><Waves size={19} strokeWidth={2.5} aria-hidden="true" /></span>
      <span><span className="block text-[15px] font-bold tracking-tight text-white">LakeGuard <span className="font-medium text-slate-400">AI</span></span><span className="mt-0.5 block text-[10px] font-semibold uppercase tracking-[0.17em] text-slate-600">Reliable data, governed</span></span>
    </Link>
  );
}

function titleFor(pathname: string) {
  if (pathname.startsWith("/datasets")) return "Data sources";
  if (pathname.startsWith("/runs")) return "Pipeline runs";
  if (pathname.startsWith("/quality")) return "Data quality";
  if (pathname.startsWith("/agents")) return "Agent operations";
  if (pathname.startsWith("/approvals")) return "Approval inbox";
  if (pathname.startsWith("/lakehouse")) return "Lakehouse";
  if (pathname.startsWith("/settings")) return "Settings";
  if (pathname.startsWith("/audit")) return "Audit events";
  if (pathname.startsWith("/login")) return "Operator sign in";
  return "Overview";
}

export function Shell({ children }: { children: React.ReactNode }) {
  return <AppShell>{children}</AppShell>;
}
