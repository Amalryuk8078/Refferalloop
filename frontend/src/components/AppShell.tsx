"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useAuth } from "@/lib/auth";
import { Icon, VerifiedBadge } from "./ui";

const NAV = [
  { href: "/", label: "Home", icon: "home", match: (p: string) => p === "/" },
  { href: "/referrals", label: "Referrals", icon: "handshake", match: (p: string) => p.startsWith("/referrals") },
  { href: "/community", label: "Community", icon: "forum", match: (p: string) => p.startsWith("/community") },
  { href: "/companies", label: "Companies", icon: "apartment", match: (p: string) => p.startsWith("/companies") || p.startsWith("/explore") },
  { href: "/interviews", label: "Interviews", icon: "record_voice_over", match: (p: string) => p.startsWith("/interviews") },
];

type Theme = "light" | "dark" | null;

function useTheme(): [Theme, () => void] {
  const [theme, setTheme] = useState<Theme>(null);
  useEffect(() => {
    let saved: Theme = null;
    try {
      saved = (localStorage.getItem("referloop.theme") as Theme) ?? null;
    } catch {
      /* ignore */
    }
    if (saved) document.documentElement.dataset.theme = saved;
    setTheme(saved);
  }, []);
  const toggle = () => {
    const current = theme ?? (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    const next = current === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem("referloop.theme", next);
    } catch {
      /* ignore */
    }
    setTheme(next);
  };
  return [theme, toggle];
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuth();
  const [createOpen, setCreateOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [theme, toggleTheme] = useTheme();
  const menuRef = useRef<HTMLDivElement>(null);
  const isMod = user?.role === "MODERATOR" || user?.role === "ADMIN";
  const verified = user?.memberships.filter((m) => m.status === "VERIFIED") ?? [];

  useEffect(() => {
    const close = (e: MouseEvent) => menuRef.current && !menuRef.current.contains(e.target as Node) && setMenuOpen(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);
  useEffect(() => setMenuOpen(false), [pathname]);

  return (
    <div className="min-h-screen flex flex-col">
      <header className="sticky top-0 z-30 h-16 border-b border-outline-variant bg-surface-lowest/95 backdrop-blur-sm">
        <div className="h-full max-w-[1280px] mx-auto px-4 lg:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 md:gap-4 min-w-0 flex-1 max-w-md">
            <Logo />
            <Link
              href="/companies"
              className="hidden sm:flex items-center gap-2 flex-1 max-w-[260px] h-9 px-3 rounded-lg border border-outline-variant bg-surface-low hover:bg-surface-container text-body text-outline"
            >
              <Icon name="search" className="text-[18px]" />
              <span className="truncate">Search companies</span>
            </Link>
          </div>

          <nav aria-label="Primary navigation" className="hidden md:flex items-stretch h-full gap-1 shrink-0">
            {NAV.map((n) => (
              <TopTab key={n.href} href={n.href} icon={n.icon} label={n.label} active={n.match(pathname)} />
            ))}
            {isMod && <TopTab href="/moderation" icon="shield" label="Moderation" active={pathname.startsWith("/moderation")} />}
          </nav>

          <div className="flex items-center gap-1.5 sm:gap-2 shrink-0 md:pl-2 md:border-l md:border-outline-variant">
            <Link href="/companies" aria-label="Search" className="sm:hidden p-2 rounded-lg text-on-surface-variant hover:bg-surface-low">
              <Icon name="search" className="text-[22px]" />
            </Link>
            {user && (
              <button
                type="button"
                onClick={() => setCreateOpen(true)}
                className="hidden md:inline-flex items-center gap-1.5 h-9 px-3 rounded-lg bg-primary text-on-primary text-[13px] font-semibold hover:opacity-90"
              >
                <Icon name="add" className="text-[18px]" /> Post
              </button>
            )}
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
              className="p-2 rounded-lg text-on-surface-variant hover:bg-surface-low"
            >
              <Icon name={theme === "dark" ? "light_mode" : "dark_mode"} className="text-[20px]" />
            </button>
            {user ? (
              <div ref={menuRef} className="relative">
                <button
                  type="button"
                  onClick={() => setMenuOpen((o) => !o)}
                  aria-expanded={menuOpen}
                  aria-label="Account menu"
                  className="flex flex-col items-center justify-center gap-1 px-2 h-12 rounded-lg hover:bg-surface-low"
                >
                  <span className="w-6 h-6 rounded-full bg-primary text-on-primary font-headline text-[10px] font-bold flex items-center justify-center">
                    {user.public_alias.replace(/[^A-Za-z0-9]/g, "").slice(0, 2).toUpperCase()}
                  </span>
                  <span className="hidden md:flex items-center text-[11px] font-medium text-on-surface-variant leading-none">
                    Me <Icon name="expand_more" className="text-[14px]" />
                  </span>
                </button>
                {menuOpen && (
                  <div className="absolute right-0 mt-2 w-72 rounded-xl border border-outline-variant bg-surface-lowest shadow-xl py-2 z-40">
                    <div className="px-4 py-3 border-b border-outline-variant">
                      <p className="text-[14px] font-semibold truncate">{user.public_alias}</p>
                      <p className="text-body-sm text-on-surface-variant">Public alias · identity private</p>
                      {verified.length > 0 && (
                        <div className="mt-2 flex flex-col gap-1">
                          {verified.map((m) => <VerifiedBadge key={m.id} label={m.badge_label} former={m.employment_status === "FORMER"} />)}
                        </div>
                      )}
                      <Link href="/profile" className="mt-3 h-8 w-full rounded-lg border border-outline-variant inline-flex items-center justify-center text-[13px] font-semibold hover:bg-surface-low">
                        View profile
                      </Link>
                    </div>
                    <MenuLink href="/verify" icon="verified_user" label="Verify a company email" />
                    {isMod && <MenuLink href="/moderation" icon="shield" label="Moderation" />}
                    <button
                      type="button"
                      onClick={() => { logout(); router.push("/"); }}
                      className="w-full flex items-center gap-3 px-4 h-10 text-[14px] text-error hover:bg-surface-low"
                    >
                      <Icon name="logout" className="text-[18px]" /> Sign out
                    </button>
                  </div>
                )}
              </div>
            ) : (
              <div className="flex items-center gap-2">
                <Link href="/login" className="hidden sm:inline-flex h-9 px-3 items-center rounded-lg text-[13px] font-semibold hover:bg-surface-low">
                  Sign in
                </Link>
                <Link href="/login?mode=register" className="h-9 px-3 inline-flex items-center rounded-lg bg-primary text-on-primary text-[13px] font-semibold">
                  Join
                </Link>
              </div>
            )}
          </div>
        </div>
      </header>

      <div className="flex-1 w-full max-w-[1200px] mx-auto px-4 lg:px-6 py-6 pb-24 md:pb-12">{children}</div>

      <nav
        aria-label="Mobile navigation"
        className="md:hidden fixed bottom-0 inset-x-0 z-30 h-16 border-t border-outline-variant bg-surface-lowest/95 backdrop-blur-sm grid grid-cols-5"
      >
        <BottomTab href="/" icon="home" label="Home" active={pathname === "/"} />
        <BottomTab href="/referrals" icon="handshake" label="Referrals" active={pathname.startsWith("/referrals")} />
        <button type="button" onClick={() => setCreateOpen(true)} className="flex flex-col items-center justify-center" aria-label="Post">
          <span className="w-8 h-8 rounded-lg bg-primary text-on-primary flex items-center justify-center">
            <Icon name="add" className="text-[20px]" />
          </span>
        </button>
        <BottomTab href="/interviews" icon="record_voice_over" label="Interviews" active={pathname.startsWith("/interviews")} />
        <BottomTab href="/profile" icon="person" label="Me" active={pathname.startsWith("/profile")} />
      </nav>

      <CreateSheet open={createOpen} onClose={() => setCreateOpen(false)} />
    </div>
  );
}

function Logo() {
  return (
    <Link href="/" className="flex items-center gap-2 shrink-0">
      <span className="w-8 h-8 rounded-lg bg-primary text-on-primary flex items-center justify-center" aria-hidden="true">
        <Icon name="all_inclusive" className="text-[20px]" />
      </span>
      <span className="hidden lg:inline font-headline text-[17px] font-bold tracking-tight">ReferLoop</span>
    </Link>
  );
}

function TopTab({ href, icon, label, active }: { href: string; icon: string; label: string; active: boolean }) {
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className={`flex flex-col items-center justify-center gap-1 min-w-[72px] lg:min-w-[82px] px-2 h-full border-b-2 whitespace-nowrap ${
        active ? "border-secondary text-secondary font-semibold" : "border-transparent text-on-surface-variant hover:text-on-surface font-medium"
      }`}
    >
      <Icon name={icon} filled={active} className="text-[22px]" />
      <span className="text-[11px] leading-none">{label}</span>
    </Link>
  );
}

function BottomTab({ href, icon, label, active }: { href: string; icon: string; label: string; active: boolean }) {
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className={`flex flex-col items-center justify-center gap-1 text-[11px] font-medium ${active ? "text-secondary" : "text-outline"}`}
    >
      <Icon name={icon} filled={active} className="text-[22px]" />
      {label}
    </Link>
  );
}

function MenuLink({ href, icon, label }: { href: string; icon: string; label: string }) {
  return (
    <Link href={href} className="flex items-center gap-3 px-4 h-10 text-[14px] hover:bg-surface-low">
      <Icon name={icon} className="text-[18px] text-on-surface-variant" /> {label}
    </Link>
  );
}

const ACTIONS = [
  { key: "discussions/new", icon: "forum", label: "Start a discussion", desc: "Ask or share with your company community" },
  { key: "interviews/new", icon: "record_voice_over", label: "Share interview experience", desc: "Rounds, questions, difficulty and outcome" },
  { key: "discussions/new?category=SALARY_INSIGHT", icon: "payments", label: "Share salary insight", desc: "Anonymous compensation data" },
  { key: "referrals/new", icon: "handshake", label: "Publish a referral", desc: "Current verified employees only" },
  { key: "reviews/new", icon: "rate_review", label: "Write a review", desc: "Anonymous position review" },
  { key: "positions/suggest", icon: "work", label: "Add or update a position", desc: "Moderated before publishing" },
];

function CreateSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { user } = useAuth();
  const router = useRouter();
  const verified = user?.memberships.filter((m) => m.status === "VERIFIED") ?? [];
  const [slug, setSlug] = useState<string>("");

  useEffect(() => {
    if (open) setSlug((s) => s || verified[0]?.company_slug || "");
  }, [open, verified]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;
  const go = (href: string) => {
    onClose();
    router.push(href);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center" role="dialog" aria-modal="true" aria-label="Share something">
      <button type="button" aria-label="Close" className="absolute inset-0 bg-slate-950/50 backdrop-blur-[2px]" onClick={onClose} />
      <div className="relative w-full max-w-lg bg-surface-lowest rounded-t-2xl sm:rounded-2xl border border-outline-variant p-5 pb-8 sm:pb-5 flex flex-col gap-3 max-h-[85vh] overflow-y-auto">
        <div className="flex items-center justify-between pb-2 border-b border-outline-variant">
          <h2 className="font-headline text-[16px] font-semibold">Share something</h2>
          <button type="button" aria-label="Close" onClick={onClose} className="p-1.5 rounded-lg hover:bg-surface-low">
            <Icon name="close" />
          </button>
        </div>

        {!user ? (
          <div className="flex flex-col gap-3">
            <p className="text-body text-on-surface-variant">Sign in and verify your company email to contribute.</p>
            <button type="button" onClick={() => go("/login")} className="h-10 rounded-lg bg-primary text-on-primary font-semibold">Sign in</button>
          </div>
        ) : verified.length === 0 ? (
          <div className="flex flex-col gap-3">
            <p className="text-body text-on-surface-variant">
              Contributions are tied to a verified company membership. Verify your official work email to join your company community.
            </p>
            <button type="button" onClick={() => go("/verify")} className="h-10 rounded-lg bg-primary text-on-primary font-semibold inline-flex items-center justify-center gap-2">
              <Icon name="verified_user" /> Verify as an employee
            </button>
          </div>
        ) : (
          <>
            <label className="flex flex-col gap-1.5">
              <span className="text-label font-semibold">Post as</span>
              <select value={slug} onChange={(e) => setSlug(e.target.value)} className="rounded-lg border border-outline-variant bg-surface-lowest px-3 py-2.5 text-body">
                {verified.map((m) => <option key={m.id} value={m.company_slug}>{m.badge_label}</option>)}
              </select>
            </label>
            <ul className="flex flex-col gap-1">
              {ACTIONS.map((a) => (
                <li key={a.key}>
                  <button type="button" onClick={() => go(`/companies/${slug}/${a.key}`)} className="w-full flex items-center gap-3 p-3 rounded-lg border border-transparent hover:border-outline-variant hover:bg-surface-low text-left">
                    <span className="w-10 h-10 rounded-lg bg-secondary-container text-on-secondary-container flex items-center justify-center">
                      <Icon name={a.icon} />
                    </span>
                    <span>
                      <span className="block text-[14px] font-semibold">{a.label}</span>
                      <span className="block text-body-sm text-on-surface-variant">{a.desc}</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </div>
  );
}
