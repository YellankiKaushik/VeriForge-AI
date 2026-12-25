"use client";

import {
  Activity, Bot, Boxes, Database, FileClock, LayoutDashboard, LockKeyhole,
  Menu, Settings2, ShieldCheck, Waves, X,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Brand } from "@/components/brand";
import { useSession } from "@/components/session-provider";
import { Button } from "@/components/ui";

const sections = [
  { label: "Workspace", links: [{ href: "/", label: "Overview", icon: LayoutDashboard }] },
  { label: "Data", links: [
    { href: "/datasets", label: "Data sources", icon: Database },
    { href: "/quality", label: "Data quality", icon: Waves },
  ] },
  { label: "Operations", links: [
    { href: "/runs", label: "Pipeline runs", icon: Activity },
    { href: "/agents", label: "Agent operations", icon: Bot },
    { href: "/approvals", label: "Approval inbox", icon: ShieldCheck },
  ] },
  { label: "Platform", links: [
    { href: "/lakehouse", label: "Lakehouse", icon: Boxes },
    { href: "/audit", label: "Audit events", icon: FileClock },
    { href: "/settings", label: "Settings", icon: Settings2 },
  ] },
];

function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);
  const [sessionError, setSessionError] = useState<string | null>(null);
  const menuButton = useRef<HTMLButtonElement>(null);
  const mobileMenu = useRef<HTMLElement>(null);
  const { canMutate, logout } = useSession();
  useEffect(() => {
    if (!menuOpen) return;
    const menu = mobileMenu.current;
    const trigger = menuButton.current;
    menu?.querySelector<HTMLButtonElement>("button")?.focus();
    function handleKey(event: KeyboardEvent) {
      if (event.key === "Escape") setMenuOpen(false);
      if (event.key !== "Tab" || !menu) return;
      const elements = Array.from(menu.querySelectorAll<HTMLElement>("a[href], button:not([disabled])"));
      if (event.shiftKey && document.activeElement === elements[0]) { event.preventDefault(); elements.at(-1)?.focus(); }
      else if (!event.shiftKey && document.activeElement === elements.at(-1)) { event.preventDefault(); elements[0]?.focus(); }
    }
    document.addEventListener("keydown", handleKey);
    return () => { document.removeEventListener("keydown", handleKey); trigger?.focus(); };
  }, [menuOpen]);

  async function signOut() {
    setSessionError(null);
    try { await logout(); }
    catch { setSessionError("The API did not confirm sign out. The session may still be active."); }
  }

  const navigation = (
    <nav aria-label="Primary" className="space-y-5">
      {sections.map((section) => <div key={section.label}>
        <p className="mb-1.5 px-4 text-xs font-semibold text-muted">{section.label}</p>
        <ul className="space-y-0.5">
          {section.links.map(({ href, label, icon: Icon }) => {
            const active = isActive(pathname, href);
            return <li key={href}><Link href={href} aria-current={active ? "page" : undefined}
              onClick={() => setMenuOpen(false)}
              className={`flex min-h-10 items-center gap-3.5 rounded-full px-4 text-sm font-medium transition-colors ${active ? "bg-accent-soft text-accent-strong" : "text-muted hover:bg-subtle hover:text-ink"}`}>
              <Icon size={19} strokeWidth={1.8} aria-hidden="true" />{label}
            </Link></li>;
          })}
        </ul>
      </div>)}
    </nav>
  );
  const current = sections.flatMap((section) => section.links).find((link) => isActive(pathname, link.href))?.label
    ?? (pathname === "/login" ? "Operator sign in" : "Workspace");
  const isLogin = pathname === "/login";

  return <div className="min-h-screen bg-canvas text-ink">
    <a href="#main-content" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-surface focus:p-3">Skip to content</a>
    <header className="sticky top-0 z-20 border-b border-line bg-surface">
      <div className="flex h-16 items-center justify-between gap-3 px-4 sm:px-6">
        <div className="flex min-w-0 items-center gap-3">
          {!isLogin && <button ref={menuButton} className="grid size-11 place-items-center rounded-full text-muted hover:bg-subtle lg:hidden" aria-label="Open navigation" aria-expanded={menuOpen} onClick={() => setMenuOpen(true)}><Menu size={21} aria-hidden="true" /></button>}
          <Brand />
          <span className="hidden h-6 w-px bg-line sm:block" />
          <span className="hidden text-sm text-muted sm:block">{current}</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="hidden items-center gap-2 rounded-full border border-line px-3 py-1.5 text-xs font-medium text-muted sm:inline-flex"><span className="size-2 rounded-full bg-good" />Local workspace</span>
          {!isLogin && (canMutate ? <Button variant="secondary" className="min-h-10 px-3" onClick={() => void signOut()}><LockKeyhole size={16} aria-hidden="true" />Sign out</Button> :
            <Link href="/login" className="inline-flex min-h-10 items-center gap-2 rounded-full border border-line px-4 text-sm font-semibold text-accent-strong hover:bg-subtle"><LockKeyhole size={16} aria-hidden="true" />Operator sign in</Link>)}
        </div>
      </div>
    </header>
    {!isLogin && <aside className="fixed bottom-0 left-0 top-16 hidden w-[248px] overflow-y-auto border-r border-line bg-surface px-4 py-6 lg:block">{navigation}</aside>}
    {menuOpen && <button className="fixed inset-0 z-30 bg-black/40 lg:hidden" aria-hidden="true" tabIndex={-1} onClick={() => setMenuOpen(false)} />}
    {menuOpen && <aside ref={mobileMenu} role="dialog" aria-modal="true" aria-label="Navigation" className="fixed inset-y-0 left-0 z-40 w-[min(300px,85vw)] overflow-y-auto border-r border-line bg-surface px-4 py-4 shadow-lg lg:hidden">
      <div className="mb-6 flex items-center justify-between"><Brand /><button className="grid size-11 place-items-center rounded-full hover:bg-subtle" onClick={() => setMenuOpen(false)} aria-label="Close navigation"><X size={20} aria-hidden="true" /></button></div>
      {navigation}
    </aside>}
    <div className={isLogin ? "" : "lg:pl-[248px]"}>
      {sessionError && <p className="mx-4 mt-4 rounded-lg bg-danger-soft p-3 text-sm text-danger" role="alert">{sessionError}</p>}
      <main id="main-content" className="mx-auto min-h-[calc(100vh-64px)] max-w-[1600px] px-4 py-6 sm:px-6 lg:px-8">{children}</main>
    </div>
  </div>;
}

export function Shell({ children }: { children: React.ReactNode }) {
  return <AppShell>{children}</AppShell>;
}
