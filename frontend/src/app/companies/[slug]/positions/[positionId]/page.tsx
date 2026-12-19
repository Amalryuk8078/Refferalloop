"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { DiscussionCard, InterviewCard, RatingBreakdown, ReferralCard, ReviewCard } from "@/components/cards";
import { Alert, Badge, ButtonLink, Card, Empty, Icon, SideCard, Skeleton, useLoad } from "@/components/ui";
import {
  api,
  timeAgo,
  type AggregateRating,
  type Discussion,
  type Interview,
  type Position,
  type PositionRevision,
  type Referral,
  type Review,
  type ViewerContext,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";

type Tab = "overview" | "reviews" | "interviews" | "salaries" | "referrals";

export default function PositionDetail() {
  const { slug, positionId } = useParams<{ slug: string; positionId: string }>();
  const { user } = useAuth();
  const [tab, setTab] = useState<Tab>("overview");
  const pos = useLoad(() => api<Position>(`/api/companies/${slug}/positions/${positionId}`), [slug, positionId]);
  const reviews = useLoad(() => api<{ aggregate: AggregateRating; reviews: Review[] }>(`/api/companies/${slug}/reviews?position_id=${positionId}`), [slug, positionId]);
  const interviews = useLoad(() => api<Interview[]>(`/api/companies/${slug}/interviews?position_id=${positionId}`), [slug, positionId]);
  const salaries = useLoad(() => api<Discussion[]>(`/api/companies/${slug}/discussions?category=SALARY_INSIGHT&position_id=${positionId}`), [slug, positionId, user?.id]);
  const referrals = useLoad(() => api<Referral[]>(`/api/companies/${slug}/referrals?position_id=${positionId}`), [slug, positionId]);
  const history = useLoad(() => api<PositionRevision[]>(`/api/companies/${slug}/positions/${positionId}/revisions`), [slug, positionId]);
  const viewer = useLoad(() => api<ViewerContext>(`/api/companies/${slug}/viewer`), [slug, user?.id]);
  const can = (p: string) => viewer.data?.permissions.includes(p) ?? false;

  if (pos.error) {
    return (
      <Empty icon="work_off" title="Position not found">
        <Link href={`/companies/${slug}?tab=positions`} className="text-secondary font-semibold">Back to positions</Link>
      </Empty>
    );
  }
  if (!pos.data) return <Skeleton rows={4} />;
  const p = pos.data;

  const tabs: [Tab, string, number | undefined][] = [
    ["overview", "Overview", undefined],
    ["reviews", "Reviews", reviews.data?.reviews.length],
    ["interviews", "Interview questions", interviews.data?.length],
    ["salaries", "Salary insights", salaries.data?.length],
    ["referrals", "Related referrals", referrals.data?.length],
  ];

  return (
    <div className="max-w-5xl flex flex-col gap-5">
      <Link href={`/companies/${slug}?tab=positions`} className="text-[13px] font-medium text-on-surface-variant inline-flex items-center gap-1 hover:text-on-surface">
        <Icon name="arrow_back" className="text-[18px]" /> Back to positions
      </Link>

      <Card className="!p-6">
        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
          <div className="min-w-0">
            <p className="text-[12px] text-outline">{p.department} · {p.required_experience} · {p.work_arrangement} · version {p.version}</p>
            <h1 className="mt-1 font-headline text-[26px] sm:text-[30px] leading-tight font-bold tracking-tight">{p.title}</h1>
            <p className="mt-2 text-[13px] font-mono text-on-surface-variant">{p.technical_skills.join(" · ")}</p>
          </div>
          <div className="flex flex-wrap gap-2 shrink-0">
            {can("review.write") && (
              <ButtonLink href={`/companies/${slug}/reviews/new?position_id=${p.id}`} variant="outline" className="h-9">
                <Icon name="star" className="text-[18px]" /> Review
              </ButtonLink>
            )}
            {can("interview.share") && (
              <ButtonLink href={`/companies/${slug}/interviews/new?position_id=${p.id}`} variant="outline" className="h-9">
                <Icon name="record_voice_over" className="text-[18px]" /> Share interview
              </ButtonLink>
            )}
            {can("position.suggest") ? (
              <ButtonLink href={`/companies/${slug}/positions/suggest?position_id=${p.id}`} className="h-9">
                <Icon name="edit_note" className="text-[18px]" /> Suggest update
              </ButtonLink>
            ) : (
              !viewer.data?.membership && <ButtonLink href={`/verify?company=${slug}`} className="h-9">Verify to contribute</ButtonLink>
            )}
          </div>
        </div>
      </Card>

      <nav className="border-b border-outline-variant" aria-label="Position sections">
        <div className="flex gap-1 overflow-x-auto no-scrollbar" role="tablist">
          {tabs.map(([id, label, n]) => (
            <button
              key={id}
              role="tab"
              type="button"
              aria-selected={tab === id}
              onClick={() => setTab(id)}
              className={`h-11 px-3.5 text-[14px] font-medium border-b-2 -mb-px whitespace-nowrap ${
                tab === id ? "border-secondary text-secondary" : "border-transparent text-on-surface-variant hover:text-on-surface"
              }`}
            >
              {label}
              {n != null && <span className="ml-1 text-outline tabular-nums">({n})</span>}
            </button>
          ))}
        </div>
      </nav>

      {tab === "overview" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-8 flex flex-col gap-4">
            <Card as="section">
              <Detail label="Responsibilities">{p.responsibilities}</Detail>
              <Detail label="Interview process">{p.interview_process}</Detail>
              <Detail label="Career progression">{p.career_progression}</Detail>
            </Card>
            {history.data && history.data.length > 0 && (
              <Card as="section">
                <h2 className="font-headline text-[15px] font-semibold">Version history</h2>
                <ol className="flex flex-col gap-2">
                  {history.data.map((h) => (
                    <li key={h.id} className="text-body flex gap-2 items-start">
                      <Badge tone={h.change_type === "CREATE" ? "success" : "secondary"}>{h.change_type}</Badge>
                      <span className="flex-1">
                        {h.change_summary}
                        <span className="block text-body-sm text-on-surface-variant">{h.badge_label} · {timeAgo(h.created_at)}</span>
                      </span>
                    </li>
                  ))}
                </ol>
              </Card>
            )}
          </div>
          <div className="lg:col-span-4 flex flex-col gap-4">
            <SideCard title="Compensation">
              <p className="font-headline text-[20px] font-bold">{p.salary_range}</p>
              <p className="text-[12px] text-on-surface-variant">
                {p.review_count} reviews · {salaries.data?.length ?? 0} salary insights from verified employees
              </p>
            </SideCard>
            {reviews.data && <RatingBreakdown agg={reviews.data.aggregate} />}
          </div>
        </div>
      )}

      {tab === "reviews" && (
        <div className="max-w-3xl flex flex-col gap-4">
          {!reviews.data ? <Skeleton /> : reviews.data.reviews.length === 0 ? <Empty icon="rate_review" title="No reviews for this position yet" /> : reviews.data.reviews.map((r) => <ReviewCard key={r.id} r={r} />)}
        </div>
      )}
      {tab === "interviews" && (
        <div className="max-w-3xl flex flex-col gap-4">
          {!interviews.data ? <Skeleton /> : interviews.data.length === 0 ? <Empty icon="record_voice_over" title="No interview reports for this role yet" /> : interviews.data.map((i) => <InterviewCard key={i.id} i={i} showCompany={false} />)}
        </div>
      )}
      {tab === "salaries" && (
        <div className="max-w-3xl flex flex-col gap-4">
          {salaries.error && <Alert>{salaries.error}</Alert>}
          {!salaries.data ? <Skeleton /> : salaries.data.length === 0 ? <Empty icon="payments" title="No salary insights for this role yet" /> : salaries.data.map((d) => <DiscussionCard key={d.id} d={d} />)}
        </div>
      )}
      {tab === "referrals" && (
        <div className="max-w-3xl flex flex-col gap-4">
          {!referrals.data ? <Skeleton /> : referrals.data.length === 0 ? <Empty icon="handshake" title="No open referrals for this role" /> : referrals.data.map((r) => <ReferralCard key={r.id} r={r} showCompany={false} />)}
        </div>
      )}
    </div>
  );
}

function Detail({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <p className="font-mono text-[11px] uppercase text-on-surface-variant mb-1">{label}</p>
      <div className="text-[14px] leading-relaxed whitespace-pre-line">{children}</div>
    </div>
  );
}
