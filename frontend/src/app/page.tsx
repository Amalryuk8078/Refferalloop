"use client";

import Link from "next/link";
import { useState } from "react";
import { DiscussionCard, ReferralCard } from "@/components/cards";
import { Alert, ButtonLink, Empty, Icon, Monogram, Skeleton, useLoad, VerifiedBadge } from "@/components/ui";
import { api, DIFFICULTY_LABEL, type CompanyCard, type Discussion, type Interview, type Referral } from "@/lib/api";
import { useAuth } from "@/lib/auth";

interface Stats {
  companies: number;
  verified_employees: number;
  open_referrals: number;
  reviews: number;
  interviews: number;
  discussions: number;
}

export default function Home() {
  const { user, loading } = useAuth();
  if (loading) return <Skeleton rows={3} />;
  return user ? <Dashboard /> : <Landing />;
}

/* ------------------------------------------------------------------ Landing (signed out) */

function Landing() {
  const stats = useLoad(() => api<Stats>("/api/stats"), []);
  const referrals = useLoad(() => api<Referral[]>("/api/referrals"), []);
  const companies = useLoad(() => api<CompanyCard[]>("/api/companies"), []);
  const s = stats.data;

  return (
    <div className="flex flex-col gap-16 lg:gap-20 py-4 lg:py-10">
      <section className="grid lg:grid-cols-12 gap-10 lg:gap-12 items-stretch">
        <div className="lg:col-span-7 flex flex-col justify-center">
          <p className="text-[12px] font-semibold text-secondary tracking-wide mb-4">Referrals, reviews, interviews, and anonymous discussions</p>
          <h1 className="font-headline text-[36px] sm:text-[48px] lg:text-[3.35rem] font-bold tracking-tight leading-[1.08] max-w-xl">
            Your next opportunity might come from a stranger.
          </h1>
          <p className="mt-6 text-[16px] sm:text-[18px] text-on-surface-variant leading-relaxed max-w-xl">
            Connect with verified employees for internal referrals, ask honest questions anonymously, compare real salaries, and prepare
            with recent interview reports — all under one account.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-4">
            <ButtonLink href="/login?mode=register" className="h-12 px-6 text-[15px]">
              Create free account <Icon name="arrow_forward" className="text-[18px]" />
            </ButtonLink>
            <Link href="/referrals" className="text-[14px] font-medium underline underline-offset-4 decoration-outline-variant hover:decoration-secondary hover:text-secondary">
              Browse open referrals
            </Link>
          </div>
          <p className="mt-4 text-[12px] text-outline">One login for job seekers and verified employees. Work emails are never shown publicly.</p>
        </div>
        <div className="lg:col-span-5 rounded-2xl border border-outline-variant bg-surface-lowest p-6 flex flex-col gap-4 justify-center">
          <p className="font-mono text-[11px] uppercase text-outline">How verification works</p>
          {[
            ["person_add", "Create one account", "Use a personal email. Browse, request referrals and read insights right away."],
            ["mark_email_read", "Verify your work email", "We send a one-time code to your company inbox. Only a one-way hash is stored."],
            ["verified", "Get a company badge", "“Verified TCS Employee” unlocks posting in that company's community only."],
            ["update", "Stay current", "Badges expire and can be revoked, so verification reflects current employment."],
          ].map(([icon, title, body]) => (
            <div key={title} className="flex gap-3">
              <span className="w-9 h-9 shrink-0 rounded-lg bg-secondary-container text-on-secondary-container flex items-center justify-center">
                <Icon name={icon!} className="text-[20px]" />
              </span>
              <div>
                <p className="text-[14px] font-semibold">{title}</p>
                <p className="text-[13px] text-on-surface-variant leading-relaxed">{body}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="pt-8 border-t border-outline-variant grid grid-cols-2 md:grid-cols-4 gap-8" aria-label="Platform statistics">
        {[
          [s?.companies, "Company communities"],
          [s?.verified_employees, "Verified employees contributing"],
          [s?.open_referrals, "Open employee referrals"],
          ["100%", "Private work email verification"],
        ].map(([v, label]) => (
          <div key={label as string}>
            <div className="font-headline text-[28px] sm:text-[32px] font-bold tabular-nums">{v ?? "—"}</div>
            <div className="mt-1 text-[14px] text-on-surface-variant">{label}</div>
          </div>
        ))}
      </section>

      <section className="flex flex-col gap-8">
        <div className="max-w-2xl">
          <h2 className="font-headline text-[28px] sm:text-[30px] font-bold tracking-tight">Built for how hiring actually works</h2>
          <p className="mt-3 text-[16px] text-on-surface-variant leading-relaxed">
            Cold job boards hide what teams are really like. ReferLoop pairs direct employee referrals with candid workplace knowledge so
            every application is informed.
          </p>
        </div>
        <div className="grid lg:grid-cols-3 gap-6">
          {[
            ["handshake", "01. Verified referral marketplace", "Reach the team directly", "Browse open referrals posted by current, verified employees — each one tied to a specific company badge."],
            ["shield_person", "02. Company-scoped trust", "One login, many verified communities", "Verify a work email per company. A TCS badge never unlocks Infosys; former employees are labelled as such."],
            ["forum", "03. Anonymous discussions", "Real answers on culture, promos and pay", "Read threads, interview reports and salary insights from verified peers — with aliases, never identities."],
          ].map(([icon, kicker, title, body]) => (
            <div key={kicker} className="rounded-2xl border border-outline-variant bg-surface-lowest p-7">
              <div className="inline-flex items-center gap-2 text-[12px] font-semibold text-secondary mb-3">
                <Icon name={icon!} className="text-[18px]" /> {kicker}
              </div>
              <h3 className="font-headline text-[20px] font-semibold">{title}</h3>
              <p className="mt-2.5 text-[14px] text-on-surface-variant leading-relaxed">{body}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="flex flex-col gap-6">
        <SectionHead title="Active employee referrals" subtitle="Open opportunities currently published by verified employees." href="/referrals" cta="Browse all referrals" />
        <div className="grid md:grid-cols-3 gap-5">
          {referrals.data?.slice(0, 3).map((r) => (
            <Link key={r.id} href={`/referrals/${r.id}`} className="rounded-xl border border-outline-variant bg-surface-lowest p-5 hover:border-outline flex flex-col">
              <div className="flex items-start gap-3">
                <Monogram text={initialsOf(r.company_name)} />
                <div className="min-w-0">
                  <div className="text-[14px] font-semibold leading-snug">{r.title}</div>
                  <div className="text-[12px] text-on-surface-variant mt-0.5">{r.company_name}</div>
                </div>
              </div>
              <div className="mt-4 text-[12px] text-outline">{r.location} · {r.experience_required} · {r.work_arrangement}</div>
              <div className="mt-auto pt-4 border-t border-outline-variant flex items-center justify-between text-[12px]">
                <VerifiedBadge label="Verified employee" />
                <span className="text-secondary font-medium">View details</span>
              </div>
            </Link>
          ))}
          {referrals.data?.length === 0 && <p className="text-body text-on-surface-variant">No open referrals right now.</p>}
        </div>
      </section>

      <section className="flex flex-col gap-6">
        <SectionHead title="Company communities" subtitle="Positions, salary insights, reviews and interview questions organised by company." href="/companies" cta="Explore directory" />
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {companies.data?.slice(0, 6).map((c) => (
            <Link key={c.id} href={`/companies/${c.slug}`} className="rounded-xl border border-outline-variant bg-surface-lowest p-5 hover:border-outline flex items-start gap-3.5">
              <Monogram text={c.logo_monogram} color={c.brand_color} />
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-[14px] truncate">{c.name}</span>
                  {c.overall_rating != null && <span className="text-[12px] font-mono tabular-nums">{c.overall_rating.toFixed(1)} / 5</span>}
                </div>
                <div className="text-[12px] text-outline mt-0.5 truncate">{c.industry}</div>
                <div className="text-[12px] text-on-surface-variant mt-3 tabular-nums">
                  {c.verified_contributor_count} verified · {c.active_referral_count} referrals · {c.position_count} positions
                </div>
              </div>
            </Link>
          ))}
        </div>
      </section>

      <section className="rounded-2xl border border-outline-variant bg-surface-lowest p-8 sm:p-12 flex flex-col sm:flex-row sm:items-center justify-between gap-6">
        <div className="max-w-xl">
          <h2 className="font-headline text-[26px] sm:text-[30px] font-bold tracking-tight">Start with one account</h2>
          <p className="mt-2 text-[15px] text-on-surface-variant">
            Request referrals, prepare for interviews, and verify your work email later if you want to refer others or share verified company insights.
          </p>
        </div>
        <div className="flex items-center gap-3 shrink-0">
          <ButtonLink href="/login" variant="outline" className="h-12 px-5">Sign in</ButtonLink>
          <ButtonLink href="/login?mode=register" className="h-12 px-5">Create account</ButtonLink>
        </div>
      </section>

      <footer className="pt-8 border-t border-outline-variant flex flex-col sm:flex-row sm:items-center justify-between gap-4 text-[12px] text-outline">
        <span>ReferLoop · Your next opportunity might come from a stranger.</span>
        <nav className="flex flex-wrap gap-6" aria-label="Footer">
          <Link href="/referrals" className="hover:text-on-surface">Referrals</Link>
          <Link href="/companies" className="hover:text-on-surface">Companies</Link>
          <Link href="/community" className="hover:text-on-surface">Community</Link>
          <Link href="/interviews" className="hover:text-on-surface">Interviews</Link>
        </nav>
      </footer>
    </div>
  );
}

function SectionHead({ title, subtitle, href, cta }: { title: string; subtitle: string; href: string; cta: string }) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
      <div>
        <h2 className="font-headline text-[24px] sm:text-[28px] font-bold tracking-tight">{title}</h2>
        <p className="mt-1.5 text-[14px] text-on-surface-variant">{subtitle}</p>
      </div>
      <ButtonLink href={href} variant="outline" className="h-9 shrink-0">
        {cta} <Icon name="arrow_forward" className="text-[16px]" />
      </ButtonLink>
    </div>
  );
}

function initialsOf(name: string) {
  return name.split(/\s+/).map((w) => w[0]).join("").slice(0, 3).toUpperCase();
}

/* ------------------------------------------------------------------ Dashboard (signed in) */

const TABS = [
  { id: "for-you", label: "For You" },
  { id: "referrals", label: "Referrals" },
  { id: "discussions", label: "Discussions" },
  { id: "salaries", label: "Salaries" },
  { id: "latest", label: "Latest" },
] as const;

function Dashboard() {
  const { user } = useAuth();
  const [tab, setTab] = useState<(typeof TABS)[number]["id"]>("for-you");
  const referrals = useLoad(() => api<Referral[]>("/api/referrals"), []);
  const feedQs = tab === "salaries" ? "?category=SALARY_INSIGHT" : tab === "for-you" ? "?sort=top" : "";
  const feed = useLoad(() => api<Discussion[]>(`/api/feed${feedQs}`), [feedQs, user?.id]);
  const interviews = useLoad(() => api<Interview[]>("/api/interviews"), []);
  const companies = useLoad(() => api<CompanyCard[]>("/api/companies"), []);
  const verified = user!.memberships.filter((m) => m.status === "VERIFIED");
  const canReferAt = verified.find((m) => m.employment_status === "CURRENT");
  const firstSlug = verified[0]?.company_slug;
  const showReferrals = tab === "for-you" || tab === "referrals" || tab === "latest";
  const showFeed = tab !== "referrals";

  const composeHref = (path: string) => (firstSlug ? `/companies/${firstSlug}/${path}` : "/verify");

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 lg:gap-6 items-start">
      {/* Left: identity card */}
      <aside className="hidden lg:flex lg:col-span-3 flex-col gap-4 sticky top-22">
        <section className="rounded-xl border border-outline-variant bg-surface-lowest overflow-hidden">
          <div className="h-16 bg-gradient-to-r from-indigo-900 to-slate-800" />
          <div className="px-4 pb-4 -mt-8">
            <Link href="/profile" aria-label="Open profile" className="w-16 h-16 rounded-full border-4 border-surface-lowest bg-secondary-container text-on-secondary-container font-headline text-[18px] font-bold flex items-center justify-center">
              {user!.public_alias.replace(/[^A-Za-z0-9]/g, "").slice(0, 2).toUpperCase()}
            </Link>
            <Link href="/profile" className="mt-2.5 block font-headline text-[16px] font-bold hover:text-secondary truncate">{user!.public_alias}</Link>
            <p className="mt-0.5 text-[12px] text-on-surface-variant">Public alias · identity private</p>
            <div className="mt-2 flex flex-col gap-1">
              {verified.map((m) => <VerifiedBadge key={m.id} label={m.badge_label} former={m.employment_status === "FORMER"} />)}
            </div>
            <div className="mt-4 pt-3 border-t border-outline-variant flex flex-col gap-2 text-[12px]">
              <Link href="/profile" className="flex justify-between text-on-surface-variant hover:text-on-surface">
                <span>Verified companies</span><span className="font-semibold text-secondary tabular-nums">{verified.length}</span>
              </Link>
              <Link href="/companies" className="flex justify-between text-on-surface-variant hover:text-on-surface">
                <span>Company communities</span><span className="font-semibold tabular-nums">{companies.data?.length ?? "—"}</span>
              </Link>
            </div>
          </div>
        </section>
        <section className="rounded-xl border border-outline-variant bg-surface-lowest p-3 flex flex-col gap-1">
          {verified.length > 0 ? (
            <>
              {canReferAt && <QuickLink href={`/companies/${canReferAt.company_slug}/referrals/new`} icon="handshake" label="Post a referral" />}
              <QuickLink href={`/companies/${firstSlug}`} icon="apartment" label="My company community" />
              <QuickLink href="/verify" icon="add_moderator" label="Verify another company" />
            </>
          ) : (
            <QuickLink href="/verify" icon="verified_user" label="Verify as an employee" strong />
          )}
          <QuickLink href="/interviews" icon="record_voice_over" label="Interview reports" />
        </section>
      </aside>

      {/* Center: composer + feed */}
      <section className="lg:col-span-6 flex flex-col gap-4 min-w-0">
        <div className="rounded-xl border border-outline-variant bg-surface-lowest p-4 flex flex-col gap-3">
          <div className="flex items-center gap-3">
            <span className="w-11 h-11 rounded-full bg-secondary-container text-on-secondary-container font-headline text-[13px] font-bold flex items-center justify-center shrink-0">
              {user!.public_alias.replace(/[^A-Za-z0-9]/g, "").slice(0, 2).toUpperCase()}
            </span>
            <Link href={composeHref("discussions/new")} className="flex-1 h-11 px-4 rounded-full border border-outline-variant bg-surface-low hover:bg-surface-container text-[14px] text-on-surface-variant flex items-center truncate">
              {verified.length ? "Ask a question or share an insight anonymously…" : "Verify your work email to start posting…"}
            </Link>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-1">
            <ComposeBtn href={composeHref("discussions/new")} icon="forum" label="Discussion" tone="text-secondary" />
            <ComposeBtn href={composeHref("interviews/new")} icon="record_voice_over" label="Interview" tone="text-success" />
            <ComposeBtn href={composeHref("reviews/new")} icon="star" label="Review" tone="text-warning" />
            {canReferAt ? (
              <ComposeBtn href={`/companies/${canReferAt.company_slug}/referrals/new`} icon="handshake" label="Referral" tone="text-sky-600" />
            ) : (
              <ComposeBtn href={composeHref("discussions/new?category=SALARY_INSIGHT")} icon="payments" label="Salary" tone="text-sky-600" />
            )}
          </div>
        </div>

        {verified.length === 0 && (
          <Alert tone="info">
            You're browsing as a job seeker. <Link href="/verify" className="font-semibold underline">Verify a company email</Link> to post in that company's community.
          </Alert>
        )}

        <div className="flex items-center gap-1 overflow-x-auto no-scrollbar pb-0.5" role="tablist" aria-label="Feed">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={tab === t.id}
              onClick={() => setTab(t.id)}
              className={`px-3 py-1.5 text-[12px] font-medium rounded-lg whitespace-nowrap shrink-0 ${
                tab === t.id ? "bg-primary text-on-primary" : "bg-surface-lowest border border-outline-variant text-on-surface-variant hover:text-on-surface"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        {showReferrals && (
          <div className="flex flex-col gap-3">
            {tab === "for-you" && <FeedHead title="Recommended referrals for you" href="/referrals" cta="See all" />}
            {!referrals.data ? <Skeleton rows={1} /> : referrals.data.length === 0 ? (
              <Empty icon="handshake" title="No open referrals" />
            ) : (
              (tab === "referrals" ? referrals.data : referrals.data.slice(0, 2)).map((r) => <ReferralCard key={r.id} r={r} />)
            )}
          </div>
        )}

        {showFeed && (
          <div className="flex flex-col gap-3">
            {tab === "for-you" && <FeedHead title="Trending discussions" href="/community" cta="All discussions" />}
            {feed.error && <Alert>{feed.error}</Alert>}
            {!feed.data ? <Skeleton rows={2} /> : feed.data.length === 0 ? (
              <Empty icon="forum" title="Nothing here yet" />
            ) : (
              feed.data.slice(0, tab === "for-you" ? 4 : 10).map((d) => (
                <DiscussionCard
                  key={d.id}
                  d={d}
                  showCompany
                  onChange={(nd) => feed.setData((all) => all?.map((x) => (x.id === nd.id ? { ...nd, company_name: x.company_name } : x)) ?? null)}
                />
              ))
            )}
          </div>
        )}

        {tab === "for-you" && (
          <div className="flex flex-col gap-3 pt-2">
            <FeedHead title="Recent interview reports" href="/interviews" cta="Browse all" />
            {interviews.data?.slice(0, 2).map((i) => (
              <Link key={i.id} href="/interviews" className="rounded-xl border border-outline-variant bg-surface-lowest p-5 hover:border-outline flex items-start gap-3.5">
                <Monogram text={i.company_monogram} color={i.company_color} />
                <div className="min-w-0 flex-1">
                  <div className="text-[12px] text-outline">{i.company_name} · {i.interview_period} · {DIFFICULTY_LABEL[i.difficulty]} · {i.rounds_count} rounds</div>
                  <div className="mt-1 font-headline text-[14px] font-semibold">{i.position_title}</div>
                  <p className="mt-1 text-[12px] text-on-surface-variant line-clamp-2 leading-relaxed">{i.technical_summary}</p>
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>

      {/* Right: companies + top discussions */}
      <aside className="hidden lg:flex lg:col-span-3 flex-col gap-4 sticky top-22">
        <section className="rounded-xl border border-outline-variant bg-surface-lowest p-4 flex flex-col gap-3.5">
          <div className="flex items-center justify-between">
            <h3 className="text-[14px] font-semibold">Company communities</h3>
            <Link href="/companies" className="text-[12px] text-secondary hover:underline">View all</Link>
          </div>
          {[...(companies.data ?? [])].sort((a, b) => b.active_referral_count - a.active_referral_count || b.verified_contributor_count - a.verified_contributor_count).slice(0, 4).map((c) => (
            <Link key={c.id} href={`/companies/${c.slug}`} className="flex items-center gap-2.5 group">
              <Monogram text={c.logo_monogram} color={c.brand_color} />
              <span className="min-w-0">
                <span className="block text-[14px] font-medium truncate group-hover:text-secondary">{c.name}</span>
                <span className="block text-[12px] text-on-surface-variant">{c.active_referral_count} open referrals</span>
              </span>
            </Link>
          ))}
        </section>
        <section className="rounded-xl border border-outline-variant bg-surface-lowest p-4 flex flex-col gap-3">
          <h3 className="text-[14px] font-semibold">Top discussions</h3>
          {feed.data?.slice(0, 4).map((d) => (
            <Link key={d.id} href={`/companies/${d.company_slug}/discussions/${d.id}`} className="block group">
              <span className="block text-[13px] font-medium leading-snug group-hover:text-secondary line-clamp-2">{d.title}</span>
              <span className="block text-[11px] text-outline mt-0.5">{d.score} votes · {d.comment_count} replies</span>
            </Link>
          ))}
        </section>
        {canReferAt && (
          <section className="rounded-xl border border-outline-variant bg-secondary-container/60 p-4 flex flex-col gap-2">
            <h3 className="text-[14px] font-semibold">Help others get referred</h3>
            <p className="text-[12px] text-on-surface-variant">Your {canReferAt.company_name} badge lets you publish referral openings.</p>
            <ButtonLink href={`/companies/${canReferAt.company_slug}/referrals/new`} className="h-9">Post a referral</ButtonLink>
          </section>
        )}
      </aside>
    </div>
  );
}

function QuickLink({ href, icon, label, strong }: { href: string; icon: string; label: string; strong?: boolean }) {
  return (
    <Link href={href} className={`flex items-center gap-2.5 px-3 py-2 rounded-lg text-[14px] hover:bg-surface-low ${strong ? "font-semibold text-secondary" : "text-on-surface-variant hover:text-on-surface"}`}>
      <Icon name={icon} className="text-[18px]" /> {label}
    </Link>
  );
}

function ComposeBtn({ href, icon, label, tone }: { href: string; icon: string; label: string; tone: string }) {
  return (
    <Link href={href} className="inline-flex items-center justify-center gap-2 py-2 rounded-lg text-[13px] font-medium text-on-surface-variant hover:bg-surface-low hover:text-on-surface">
      <Icon name={icon} className={`text-[18px] ${tone}`} /> {label}
    </Link>
  );
}

function FeedHead({ title, href, cta }: { title: string; href: string; cta: string }) {
  return (
    <div className="flex items-center justify-between px-0.5">
      <h2 className="text-[14px] font-semibold">{title}</h2>
      <Link href={href} className="text-[12px] font-medium text-secondary hover:underline inline-flex items-center gap-0.5">
        {cta} <Icon name="arrow_forward" className="text-[14px]" />
      </Link>
    </div>
  );
}
