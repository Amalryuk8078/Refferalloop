"use client";

import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { DiscussionCard, InterviewCard, RatingBreakdown, ReferralCard, ReviewCard } from "@/components/cards";
import {
  Alert,
  Badge,
  ButtonLink,
  Card,
  Chip,
  ChipRow,
  Empty,
  Icon,
  Monogram,
  SideCard,
  Skeleton,
  useLoad,
  VerifiedBadge,
} from "@/components/ui";
import {
  api,
  type AggregateRating,
  type CompanyDetail,
  type Contributor,
  type Discussion,
  type Interview,
  type Position,
  type Referral,
  type Review,
  type ViewerContext,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";

const TABS = ["overview", "positions", "referrals", "reviews", "discussions", "interviews", "salaries"] as const;
type Tab = (typeof TABS)[number];

export default function CompanyPage() {
  return (
    <Suspense fallback={<Skeleton />}>
      <CompanyCommunity />
    </Suspense>
  );
}

function Stars({ value }: { value: number }) {
  return (
    <span className="inline-flex text-warning" aria-label={`${value.toFixed(1)} out of 5`}>
      {[1, 2, 3, 4, 5].map((n) => (
        <Icon key={n} name={value >= n - 0.25 ? "star" : value >= n - 0.75 ? "star_half" : "star"} filled={value >= n - 0.75} className={`text-[16px] ${value < n - 0.75 ? "text-outline-variant" : ""}`} />
      ))}
    </span>
  );
}

function CompanyCommunity() {
  const { slug } = useParams<{ slug: string }>();
  const search = useSearchParams();
  const router = useRouter();
  const { user } = useAuth();
  const tab = (TABS.includes(search.get("tab") as Tab) ? search.get("tab") : "overview") as Tab;

  const company = useLoad(() => api<CompanyDetail>(`/api/companies/${slug}`), [slug]);
  const viewer = useLoad(() => api<ViewerContext>(`/api/companies/${slug}/viewer`), [slug, user?.id]);
  const interviews = useLoad(() => api<Interview[]>(`/api/companies/${slug}/interviews`), [slug]);

  if (company.error) {
    return (
      <Empty icon="domain_disabled" title="Company not found">
        <p>We could not locate that company community.</p>
        <Link href="/companies" className="text-secondary font-semibold">Back to directory</Link>
      </Empty>
    );
  }
  if (!company.data) return <Skeleton rows={4} />;
  const c = company.data;
  const v = viewer.data;
  const can = (p: string) => v?.permissions.includes(p) ?? false;
  const isMember = v?.membership?.status === "VERIFIED";

  const counts: Partial<Record<Tab, number>> = {
    positions: c.position_count,
    referrals: c.active_referral_count,
    reviews: c.published_review_count,
    discussions: c.discussion_count,
    interviews: interviews.data?.length,
  };

  return (
    <div className="flex flex-col gap-5">
      <Link href="/companies" className="text-[13px] font-medium text-on-surface-variant inline-flex items-center gap-1 hover:text-on-surface">
        <Icon name="arrow_back" className="text-[18px]" /> Company directory
      </Link>

      <Card className="!p-6">
        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
          <div className="flex items-start gap-4 min-w-0">
            <Monogram text={c.logo_monogram} color={c.brand_color} size="lg" />
            <div className="min-w-0">
              <h1 className="font-headline text-[26px] sm:text-[30px] leading-tight font-bold tracking-tight">{c.name}</h1>
              <p className="mt-1 text-[14px] text-on-surface-variant">
                {c.industry} · {c.headquarters}
                {c.parent_company && <> · part of <Link className="underline" href={`/companies/${c.parent_company.slug}`}>{c.parent_company.name}</Link></>}
              </p>
              <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[13px] text-on-surface-variant">
                {c.overall_rating != null ? (
                  <span className="inline-flex items-center gap-1.5">
                    <Stars value={c.overall_rating} />
                    <span className="font-semibold text-on-surface tabular-nums">{c.overall_rating.toFixed(1)}</span>
                    <span>({c.published_review_count} reviews)</span>
                  </span>
                ) : (
                  <span>{c.published_review_count} reviews</span>
                )}
                <span><span className="font-semibold text-on-surface tabular-nums">{c.verified_contributor_count}</span> verified employees</span>
                <span><span className="font-semibold text-on-surface tabular-nums">{c.active_referral_count}</span> open referrals</span>
              </div>
            </div>
          </div>
          <div className="flex flex-wrap gap-2 shrink-0">
            {isMember ? (
              <>
                {can("review.write") && <ButtonLink href={`/companies/${slug}/reviews/new`} variant="outline" className="h-9"><Icon name="star" className="text-[18px]" /> Write review</ButtonLink>}
                {can("referral.publish") && <ButtonLink href={`/companies/${slug}/referrals/new`} className="h-9"><Icon name="handshake" className="text-[18px]" /> Post referral</ButtonLink>}
              </>
            ) : (
              <ButtonLink href={user ? `/verify?company=${slug}` : `/login?next=/verify?company=${slug}`} className="h-9">
                <Icon name="verified_user" className="text-[18px]" /> Verify to join
              </ButtonLink>
            )}
          </div>
        </div>
        <MembershipBanner viewer={v} companyName={c.short_name} />
      </Card>

      <nav aria-label="Company sections" className="sticky top-16 z-20 bg-surface border-b border-outline-variant">
        <div className="flex gap-1 overflow-x-auto no-scrollbar" role="tablist">
          {TABS.map((t) => (
            <button
              key={t}
              role="tab"
              type="button"
              aria-selected={tab === t}
              onClick={() => router.replace(`/companies/${slug}${t === "overview" ? "" : `?tab=${t}`}`, { scroll: false })}
              className={`h-11 px-3.5 text-[14px] font-medium capitalize border-b-2 -mb-px whitespace-nowrap ${
                tab === t ? "border-secondary text-secondary" : "border-transparent text-on-surface-variant hover:text-on-surface"
              }`}
            >
              {t}
              {counts[t] != null && <span className="ml-1 tabular-nums text-outline">({counts[t]})</span>}
            </button>
          ))}
        </div>
      </nav>

      {tab === "overview" && <Overview c={c} />}
      {tab === "positions" && <Positions slug={slug} canSuggest={can("position.suggest")} />}
      {tab === "referrals" && <Referrals slug={slug} canPublish={can("referral.publish")} />}
      {tab === "reviews" && <Reviews slug={slug} canWrite={can("review.write")} />}
      {tab === "discussions" && <Discussions slug={slug} canPost={can("discussion.post")} />}
      {tab === "interviews" && <Interviews slug={slug} items={interviews.data} canShare={can("interview.share")} />}
      {tab === "salaries" && <Salaries slug={slug} canPost={can("discussion.post")} />}
    </div>
  );
}

function MembershipBanner({ viewer, companyName }: { viewer: ViewerContext | null; companyName: string }) {
  if (!viewer) return null;
  const m = viewer.membership;
  if (m?.status === "VERIFIED") {
    return (
      <div className="flex flex-wrap items-center justify-between gap-2 pt-4 border-t border-outline-variant">
        <VerifiedBadge label={m.badge_label} former={m.employment_status === "FORMER"} />
        <span className="text-[12px] text-on-surface-variant inline-flex items-center gap-1">
          <Icon name="lock" className="text-[14px]" /> Company email private
          {m.expires_at && ` · re-verify by ${new Date(m.expires_at).toLocaleDateString()}`}
        </span>
      </div>
    );
  }
  if (!viewer.authenticated || !m) return null;
  const msg: Record<string, string> = {
    PENDING: `Your ${companyName} verification is pending review.`,
    EXPIRED: `Your ${companyName} verification expired. Re-verify to contribute again.`,
    REVOKED: `Your ${companyName} verification was revoked. You can appeal from your profile.`,
  };
  return (
    <div className="pt-4 border-t border-outline-variant">
      <Alert tone={m.status === "REVOKED" ? "error" : "warning"}>
        {msg[m.status]}{" "}
        {m.status === "EXPIRED" && <Link href={`/verify?company=${m.company_slug}`} className="font-semibold underline">Re-verify</Link>}
        {m.status === "REVOKED" && <Link href="/profile" className="font-semibold underline">Open profile</Link>}
      </Alert>
    </div>
  );
}

function Overview({ c }: { c: CompanyDetail }) {
  const contributors = useLoad(() => api<Contributor[]>(`/api/companies/${c.slug}/contributors`), [c.slug]);
  const referrals = useLoad(() => api<Referral[]>(`/api/companies/${c.slug}/referrals`), [c.slug]);
  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      <div className="lg:col-span-8 flex flex-col gap-4 min-w-0">
        <Card as="section">
          <h2 className="font-headline text-[16px] font-semibold">About {c.short_name}</h2>
          <p className="text-[14px] leading-relaxed whitespace-pre-line text-on-surface-variant">{c.overview}</p>
        </Card>

        {referrals.data && referrals.data.length > 0 && (
          <Card as="section" className="!p-0 !gap-0 overflow-hidden">
            <div className="px-5 py-4 border-b border-outline-variant flex items-center justify-between">
              <h2 className="font-headline text-[16px] font-semibold">Open referrals at {c.short_name}</h2>
              <Link href={`/companies/${c.slug}?tab=referrals`} className="text-[12px] font-medium text-secondary hover:underline">View all</Link>
            </div>
            <ul className="divide-y divide-outline-variant">
              {referrals.data.slice(0, 4).map((r) => (
                <li key={r.id} className="px-5 py-3.5 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-[14px] font-medium truncate">{r.title}</p>
                    <p className="text-[12px] text-on-surface-variant truncate">{r.location} · {r.work_arrangement} · {r.experience_required}</p>
                  </div>
                  <ButtonLink href={`/referrals/${r.id}`} variant="outline" className="h-8 text-[12px] shrink-0">View</ButtonLink>
                </li>
              ))}
            </ul>
          </Card>
        )}

        <Card as="section">
          <h2 className="font-headline text-[16px] font-semibold">Verified contributors</h2>
          {contributors.data?.length === 0 && <p className="text-body text-on-surface-variant">No verified contributors yet.</p>}
          <ul className="grid sm:grid-cols-2 gap-x-6 divide-y divide-outline-variant sm:divide-y-0">
            {contributors.data?.map((p) => (
              <li key={p.contributor_alias} className="flex items-center justify-between gap-2 py-2">
                <div className="min-w-0">
                  <p className="text-[14px] font-medium truncate">{p.contributor_alias}</p>
                  <VerifiedBadge label={p.badge_label} former={p.employment_status === "FORMER"} />
                </div>
                <span className="font-mono text-[12px] text-on-surface-variant tabular-nums">{p.contribution_count} posts</span>
              </li>
            ))}
          </ul>
          <p className="text-body-sm text-on-surface-variant">Public aliases only. Real identities and work emails are never shown.</p>
        </Card>
      </div>

      <div className="lg:col-span-4 flex flex-col gap-4">
        <SideCard title="Company info">
          <dl className="flex flex-col gap-2.5 text-[13px]">
            {[
              ["Industry", c.industry],
              ["Size", `${c.employee_count_band} employees`],
              ["Headquarters", c.headquarters],
            ].map(([k, val]) => (
              <div key={k} className="flex justify-between gap-3">
                <dt className="text-on-surface-variant">{k}</dt>
                <dd className="font-medium text-right">{val}</dd>
              </div>
            ))}
            {c.website && (
              <div className="flex justify-between gap-3">
                <dt className="text-on-surface-variant">Website</dt>
                <dd><a href={c.website} target="_blank" rel="noreferrer noopener" className="font-medium text-secondary hover:underline">{c.website.replace(/^https?:\/\/(www\.)?/, "")}</a></dd>
              </div>
            )}
          </dl>
          {c.subsidiaries.length > 0 && (
            <p className="text-[13px] text-on-surface-variant">
              Subsidiaries:{" "}
              {c.subsidiaries.map((s, i) => (
                <span key={s.id}>{i > 0 && ", "}<Link className="font-medium underline" href={`/companies/${s.slug}`}>{s.name}</Link></span>
              ))}
            </p>
          )}
          {c.relationship_note && <p className="text-[12px] text-on-surface-variant">{c.relationship_note}</p>}
        </SideCard>

        {c.aggregate_rating && <RatingBreakdown agg={c.aggregate_rating} />}

        <SideCard title="Verification domains">
          <ul className="flex flex-wrap gap-2">
            {c.domains.map((d) => (
              <li key={d.id} className="px-2.5 py-1 rounded-full border border-outline-variant font-mono text-[12px] inline-flex items-center gap-1.5">
                @{d.domain}
                {d.status !== "ACTIVE" && <Badge tone="warning">{d.status}</Badge>}
                {(d.is_shared || d.requires_manual_review) && d.status === "ACTIVE" && <Badge tone="warning">Manual</Badge>}
              </li>
            ))}
          </ul>
          <p className="text-[12px] text-on-surface-variant">
            Email proves inbox access, not every claim. Shared, legacy and unknown domains are reviewed manually; badges expire unless re-verified.
          </p>
        </SideCard>
      </div>
    </div>
  );
}

function Positions({ slug, canSuggest }: { slug: string; canSuggest: boolean }) {
  const { data, error } = useLoad(() => api<Position[]>(`/api/companies/${slug}/positions`), [slug]);
  const [dept, setDept] = useState("");
  const depts = Array.from(new Set((data ?? []).map((p) => p.department))).sort();
  const shown = (data ?? []).filter((p) => !dept || p.department === dept);
  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between gap-2">
        <ChipRow label="Department">
          <Chip active={!dept} onClick={() => setDept("")}>All departments</Chip>
          {depts.map((d) => <Chip key={d} active={dept === d} onClick={() => setDept(d)}>{d}</Chip>)}
        </ChipRow>
        {canSuggest && (
          <ButtonLink href={`/companies/${slug}/positions/suggest`} variant="outline" className="h-9 shrink-0">
            <Icon name="add" className="text-[18px]" /> Add position
          </ButtonLink>
        )}
      </div>
      {error && <Alert>{error}</Alert>}
      {!data ? <Skeleton /> : shown.length === 0 ? <Empty icon="work" title="No positions yet" /> : (
        <div className="grid md:grid-cols-2 gap-4">
          {shown.map((p) => (
            <Card key={p.id}>
              <div>
                <p className="text-[12px] text-outline">{p.department} · {p.required_experience}</p>
                <h3 className="mt-0.5 font-headline text-[16px] font-semibold">{p.title}</h3>
                <p className="mt-1 text-[13px] text-on-surface-variant line-clamp-2">{p.responsibilities}</p>
              </div>
              <p className="text-[12px] font-mono text-on-surface-variant">{p.technical_skills.slice(0, 5).join(" · ")}</p>
              <div className="mt-auto pt-3 border-t border-outline-variant flex items-center justify-between gap-2">
                <span className="text-[12px] text-on-surface-variant">
                  {p.review_count} reviews · v{p.version}
                  {p.aggregate_rating.overall_average != null && ` · ★ ${p.aggregate_rating.overall_average.toFixed(1)}`}
                </span>
                <ButtonLink href={`/companies/${slug}/positions/${p.id}`} variant="outline" className="h-8 text-[12px]">View guide</ButtonLink>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

function Referrals({ slug, canPublish }: { slug: string; canPublish: boolean }) {
  const { data, error } = useLoad(() => api<Referral[]>(`/api/companies/${slug}/referrals`), [slug]);
  return (
    <div className="max-w-3xl flex flex-col gap-4">
      {canPublish && (
        <ButtonLink href={`/companies/${slug}/referrals/new`} className="h-9 self-end">
          <Icon name="add" className="text-[18px]" /> Post referral
        </ButtonLink>
      )}
      {error && <Alert>{error}</Alert>}
      {!data ? <Skeleton /> : data.length === 0 ? <Empty icon="handshake" title="No open referrals" /> : data.map((r) => <ReferralCard key={r.id} r={r} showCompany={false} />)}
    </div>
  );
}

function Reviews({ slug, canWrite }: { slug: string; canWrite: boolean }) {
  const { data, error } = useLoad(() => api<{ aggregate: AggregateRating; reviews: Review[] }>(`/api/companies/${slug}/reviews`), [slug]);
  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      <div className="lg:col-span-8 flex flex-col gap-4 min-w-0 order-2 lg:order-1">
        {error && <Alert>{error}</Alert>}
        {!data ? <Skeleton /> : data.reviews.length === 0 ? (
          <Empty icon="rate_review" title="No reviews submitted yet">Verified employee reviews are labelled with their company badge.</Empty>
        ) : data.reviews.map((r) => <ReviewCard key={r.id} r={r} />)}
      </div>
      <div className="lg:col-span-4 flex flex-col gap-4 order-1 lg:order-2">
        {canWrite && <ButtonLink href={`/companies/${slug}/reviews/new`}><Icon name="rate_review" className="text-[18px]" /> Write a review</ButtonLink>}
        {data && <RatingBreakdown agg={data.aggregate} />}
      </div>
    </div>
  );
}

const DCATS = [
  { key: "", label: "All" },
  { key: "DISCUSSION", label: "Discussions" },
  { key: "INTERVIEW_QUESTION", label: "Tech questions" },
];

function Discussions({ slug, canPost }: { slug: string; canPost: boolean }) {
  const { user } = useAuth();
  const [cat, setCat] = useState("");
  const { data, error, setData } = useLoad(
    () => api<Discussion[]>(`/api/companies/${slug}/discussions${cat ? `?category=${cat}` : ""}`),
    [slug, cat, user?.id],
  );
  return (
    <div className="max-w-3xl flex flex-col gap-4">
      <div className="flex items-center justify-between gap-2">
        <ChipRow label="Category">
          {DCATS.map((c) => <Chip key={c.key} active={cat === c.key} onClick={() => setCat(c.key)}>{c.label}</Chip>)}
        </ChipRow>
        {canPost && (
          <ButtonLink href={`/companies/${slug}/discussions/new${cat ? `?category=${cat}` : ""}`} variant="outline" className="h-9 shrink-0">
            <Icon name="edit" className="text-[18px]" /> New post
          </ButtonLink>
        )}
      </div>
      {error && <Alert>{error}</Alert>}
      {!data ? <Skeleton /> : data.length === 0 ? <Empty icon="forum" title="No posts yet" /> : (
        data.map((d) => <DiscussionCard key={d.id} d={d} onChange={(nd) => setData((all) => all?.map((x) => (x.id === nd.id ? nd : x)) ?? null)} />)
      )}
    </div>
  );
}

function Interviews({ slug, items, canShare }: { slug: string; items: Interview[] | null; canShare: boolean }) {
  return (
    <div className="max-w-3xl flex flex-col gap-4">
      {canShare && (
        <ButtonLink href={`/companies/${slug}/interviews/new`} className="h-9 self-end">
          <Icon name="add" className="text-[18px]" /> Share experience
        </ButtonLink>
      )}
      {!items ? <Skeleton /> : items.length === 0 ? (
        <Empty icon="record_voice_over" title="No interview experiences yet">Verified employees can share rounds and questions to help candidates prepare.</Empty>
      ) : items.map((i) => <InterviewCard key={i.id} i={i} showCompany={false} />)}
    </div>
  );
}

function Salaries({ slug, canPost }: { slug: string; canPost: boolean }) {
  const { user } = useAuth();
  const { data, error, setData } = useLoad(() => api<Discussion[]>(`/api/companies/${slug}/discussions?category=SALARY_INSIGHT`), [slug, user?.id]);
  return (
    <div className="max-w-3xl flex flex-col gap-4">
      <div className="flex items-center justify-between gap-2">
        <p className="text-[13px] text-on-surface-variant">Self-reported by verified employees. Treat figures as indicative, not official.</p>
        {canPost && (
          <ButtonLink href={`/companies/${slug}/discussions/new?category=SALARY_INSIGHT`} variant="outline" className="h-9 shrink-0">
            <Icon name="payments" className="text-[18px]" /> Share salary
          </ButtonLink>
        )}
      </div>
      {error && <Alert>{error}</Alert>}
      {!data ? <Skeleton /> : data.length === 0 ? <Empty icon="payments" title="No salary insights yet" /> : (
        data.map((d) => <DiscussionCard key={d.id} d={d} onChange={(nd) => setData((all) => all?.map((x) => (x.id === nd.id ? nd : x)) ?? null)} />)
      )}
    </div>
  );
}
