"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { ReportButton } from "@/components/cards";
import { Alert, Badge, Button, Card, errText, Icon, Monogram, SideCard, Skeleton, useLoad, VerifiedBadge, WithSidebar } from "@/components/ui";
import { api, daysLeft, timeAgo, type CompanyCard, type Referral } from "@/lib/api";

export default function ReferralDetail() {
  const { id } = useParams<{ id: string }>();
  const ref = useLoad(() => api<Referral>(`/api/referrals/${id}`), [id]);
  const [showHow, setShowHow] = useState(false);
  const [closing, setClosing] = useState<string | null>(null);

  if (ref.error) return <Alert>{ref.error}</Alert>;
  if (!ref.data) return <Skeleton rows={3} />;
  const r = ref.data;
  const left = daysLeft(r.expires_at);

  const close = async () => {
    try {
      ref.setData(await api<Referral>(`/api/companies/${r.company_slug}/referrals/${r.id}/close`, { method: "POST" }));
    } catch (e) {
      setClosing(errText(e));
    }
  };

  return (
    <WithSidebar aside={<CompanyAside slug={r.company_slug} />}>
      <Link href="/referrals" className="text-[13px] font-medium text-on-surface-variant inline-flex items-center gap-1 hover:text-on-surface">
        <Icon name="arrow_back" className="text-[18px]" /> All referrals
      </Link>
      <Card className="!p-6 !gap-5">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-start gap-3.5 min-w-0">
            <Monogram text={r.company_name.split(/\s+/).map((w) => w[0]).join("").slice(0, 3).toUpperCase()} />
            <div className="min-w-0">
              <h1 className="font-headline text-[22px] sm:text-[26px] font-bold tracking-tight leading-tight">{r.title}</h1>
              <p className="mt-1 text-[14px] text-on-surface-variant">
                <Link href={`/companies/${r.company_slug}`} className="text-secondary font-medium hover:underline">{r.company_name}</Link>
                {" · "}{r.department}
              </p>
            </div>
          </div>
          {r.status === "CLOSED" ? <Badge>Closed</Badge> : left != null && left <= 3 ? <Badge tone="warning">Closing soon</Badge> : <Badge tone="success">Open</Badge>}
        </div>

        <dl className="grid grid-cols-2 sm:grid-cols-4 gap-3 p-3 rounded-lg bg-surface-low">
          {[
            ["Location", r.location],
            ["Work mode", r.work_arrangement],
            ["Experience", r.experience_required],
            ["Deadline", left == null ? "—" : left <= 0 ? "Today" : `${left} days left`],
          ].map(([k, v]) => (
            <div key={k}>
              <dt className="font-mono text-[11px] uppercase text-on-surface-variant">{k}</dt>
              <dd className="text-[14px] font-medium">{v}</dd>
            </div>
          ))}
        </dl>

        <div>
          <h2 className="font-headline text-[15px] font-semibold mb-1.5">About the role</h2>
          <p className="text-[14px] leading-relaxed whitespace-pre-line">{r.description}</p>
        </div>

        <div className="flex flex-wrap gap-2">
          {r.position_title && r.position_id && (
            <Link href={`/companies/${r.company_slug}/positions/${r.position_id}`} className="px-2.5 py-1 rounded-full border border-outline-variant font-mono text-[12px] hover:bg-surface-low">
              Position guide: {r.position_title}
            </Link>
          )}
          {r.job_code && <span className="px-2.5 py-1 rounded-full border border-outline-variant font-mono text-[12px]">Job {r.job_code}</span>}
        </div>

        <div className="flex items-center gap-3 p-3 rounded-lg border border-outline-variant">
          <span className="w-10 h-10 rounded-full bg-surface-low font-mono text-[13px] font-semibold flex items-center justify-center">
            {r.contributor_alias.replace(/[^A-Za-z0-9]/g, "").slice(0, 2).toUpperCase()}
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-[14px] font-semibold truncate">{r.contributor_alias}</p>
            <VerifiedBadge label={r.badge_label} />
          </div>
          <span className="text-[12px] text-outline">Posted {timeAgo(r.created_at)}</span>
        </div>

        {showHow && (
          <Alert tone="info">
            <p className="font-semibold mb-1">How to apply</p>
            <p className="whitespace-pre-line">{r.application_instructions}</p>
          </Alert>
        )}

        <div className="flex flex-wrap items-center gap-2 pt-4 border-t border-outline-variant">
          {r.status === "ACTIVE" && (
            <Button onClick={() => setShowHow((s) => !s)} aria-expanded={showHow}>
              <Icon name="send" className="text-[18px]" /> {showHow ? "Hide instructions" : "Request referral"}
            </Button>
          )}
          {r.is_mine && r.status === "ACTIVE" && <Button variant="outline" onClick={close}>Close referral</Button>}
          <span className="ml-auto inline-flex items-center gap-1 text-[12px] text-outline">
            <Icon name="lock" className="text-[14px]" /> The employee's work email is never shown
            <ReportButton targetType="REFERRAL" targetId={r.id} reasons={["FAKE_REFERRAL", "SPAM", "MISLEADING", "IMPERSONATION"]} />
          </span>
        </div>
        {closing && <Alert>{closing}</Alert>}
      </Card>
    </WithSidebar>
  );
}

function CompanyAside({ slug }: { slug: string }) {
  const c = useLoad(() => api<CompanyCard>(`/api/companies/${slug}`), [slug]).data;
  if (!c) return null;
  return (
    <SideCard title={`About ${c.short_name}`}>
      <div className="flex items-center gap-3">
        <Monogram text={c.logo_monogram} color={c.brand_color} />
        <div className="min-w-0">
          <p className="text-[14px] font-semibold truncate">{c.name}</p>
          <p className="text-[12px] text-on-surface-variant">{c.industry}</p>
        </div>
      </div>
      <p className="text-[13px] text-on-surface-variant line-clamp-4">{c.overview}</p>
      <div className="grid grid-cols-3 gap-2 text-center p-2 rounded-lg bg-surface-low">
        <div><p className="font-mono text-[14px] tabular-nums">{c.verified_contributor_count}</p><p className="text-[11px] text-outline">Verified</p></div>
        <div><p className="font-mono text-[14px] tabular-nums">{c.position_count}</p><p className="text-[11px] text-outline">Positions</p></div>
        <div><p className="font-mono text-[14px] tabular-nums">{c.overall_rating?.toFixed(1) ?? "—"}</p><p className="text-[11px] text-outline">Rating</p></div>
      </div>
      <Link href={`/companies/${c.slug}`} className="text-[13px] font-semibold text-secondary hover:underline">Open community</Link>
    </SideCard>
  );
}
