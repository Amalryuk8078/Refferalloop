"use client";

import Link from "next/link";
import { useState } from "react";
import {
  api,
  CATEGORY_LABEL,
  daysLeft,
  initials,
  RATING_CATEGORIES,
  timeAgo,
  DIFFICULTY_LABEL,
  OUTCOME_LABEL,
  type AggregateRating,
  type Discussion,
  type Interview,
  type Referral,
  type Review,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Alert, Avatar, Badge, Button, Card, errText, Icon, Monogram, Select, Textarea, VerifiedBadge } from "./ui";

const CAT_TONE: Record<string, "neutral" | "secondary" | "success"> = {
  DISCUSSION: "neutral",
  INTERVIEW_EXPERIENCE: "secondary",
  INTERVIEW_QUESTION: "secondary",
  SALARY_INSIGHT: "success",
};

export function DiscussionCard({
  d,
  showCompany,
  onChange,
}: {
  d: Discussion;
  showCompany?: boolean;
  onChange?: (d: Discussion) => void;
}) {
  const { user } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const href = `/companies/${d.company_slug}/discussions/${d.id}`;

  const vote = async (value: 1 | -1) => {
    setError(null);
    try {
      onChange?.(await api<Discussion>(`/api/companies/${d.company_slug}/discussions/${d.id}/vote`, { method: "POST", json: { value } }));
    } catch (e) {
      setError(errText(e));
    }
  };

  return (
    <Card>
      <header className="flex items-start gap-3">
        <Avatar text={initials(d.contributor_alias)} tone={d.category === "SALARY_INSIGHT" ? "tertiary" : "primary"} />
        <div className="min-w-0 flex-1">
          <p className="text-label font-semibold truncate">
            {d.contributor_alias} <span className="text-on-surface-variant font-normal">· {timeAgo(d.created_at)}</span>
          </p>
          <VerifiedBadge label={d.badge_label} former={d.employment_status === "FORMER"} />
        </div>
        <Badge tone={CAT_TONE[d.category] ?? "neutral"}>{CATEGORY_LABEL[d.category] ?? d.category}</Badge>
      </header>
      <Link href={href} className="flex flex-col gap-1 group">
        <h3 className="font-headline text-title font-semibold group-hover:underline">{d.title}</h3>
        <p className="text-body text-on-surface-variant line-clamp-3 whitespace-pre-line">{d.body}</p>
      </Link>
      {(d.salary_amount_text || d.interview_outcome || d.position_title || showCompany) && (
        <div className="flex flex-wrap gap-2">
          {showCompany && (
            <Link href={`/companies/${d.company_slug}`} className="px-2.5 py-0.5 rounded-full border border-outline-variant font-mono text-[12px] hover:bg-surface-low">
              {d.company_name || d.company_slug}
            </Link>
          )}
          {d.position_title && <span className="px-2.5 py-0.5 rounded-full border border-outline-variant font-mono text-[12px]">{d.position_title}</span>}
          {d.salary_amount_text && <Badge tone="success">{d.salary_amount_text}</Badge>}
          {d.interview_outcome && <Badge tone="secondary">Outcome: {d.interview_outcome}</Badge>}
        </div>
      )}
      <footer className="flex items-center gap-1 text-on-surface-variant">
        <button
          type="button"
          aria-label="Upvote"
          aria-pressed={d.user_vote === 1}
          disabled={!user}
          onClick={() => vote(1)}
          className={`w-8 h-8 rounded-full inline-flex items-center justify-center hover:bg-surface-low disabled:opacity-60 ${d.user_vote === 1 ? "text-secondary" : ""}`}
        >
          <Icon name="arrow_upward" className="text-[18px]" />
        </button>
        <span className="font-mono text-mono tabular-nums min-w-6 text-center">{d.score}</span>
        <button
          type="button"
          aria-label="Downvote"
          aria-pressed={d.user_vote === -1}
          disabled={!user}
          onClick={() => vote(-1)}
          className={`w-8 h-8 rounded-full inline-flex items-center justify-center hover:bg-surface-low disabled:opacity-60 ${d.user_vote === -1 ? "text-error" : ""}`}
        >
          <Icon name="arrow_downward" className="text-[18px]" />
        </button>
        <Link href={href} className="ml-3 inline-flex items-center gap-1 text-label hover:text-on-surface">
          <Icon name="chat_bubble_outline" className="text-[18px]" />
          <span className="font-mono tabular-nums">{d.comment_count}</span>
        </Link>
        <div className="ml-auto">
          <ReportButton targetType="DISCUSSION" targetId={d.id} />
        </div>
      </footer>
      {error && <p className="text-body-sm text-error">{error}</p>}
    </Card>
  );
}

export function ReferralCard({ r, showCompany = true }: { r: Referral; showCompany?: boolean }) {
  const [open, setOpen] = useState(false);
  const left = daysLeft(r.expires_at);
  return (
    <Card>
      <header className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          {showCompany && (
            <Link href={`/companies/${r.company_slug}?tab=referrals`} className="text-label font-semibold hover:underline">
              {r.company_name}
            </Link>
          )}
          <h3 className="font-headline text-title font-semibold"><Link href={`/referrals/${r.id}`} className="hover:text-secondary">{r.title}</Link></h3>
          <p className="text-body-sm text-on-surface-variant">
            {r.location} · {r.work_arrangement} · {r.experience_required}
            {left != null && ` · ${left <= 0 ? "Closing today" : `${left}d left`}`}
          </p>
        </div>
        {left != null && left <= 3 ? <Badge tone="warning">Closing soon</Badge> : <Badge tone="success">Open</Badge>}
      </header>
      <VerifiedBadge label={`${r.badge_label} · ${r.contributor_alias}`} />
      <p className="text-body text-on-surface-variant whitespace-pre-line">{r.description}</p>
      <div className="flex flex-wrap gap-2">
        <span className="px-2.5 py-0.5 rounded-full border border-outline-variant font-mono text-[12px]">{r.department}</span>
        {r.position_title && <span className="px-2.5 py-0.5 rounded-full border border-outline-variant font-mono text-[12px]">{r.position_title}</span>}
        {r.job_code && <span className="px-2.5 py-0.5 rounded-full border border-outline-variant font-mono text-[12px]">Job {r.job_code}</span>}
      </div>
      {open && (
        <Alert tone="info">
          <p className="font-semibold mb-1">How to apply</p>
          <p className="whitespace-pre-line">{r.application_instructions}</p>
        </Alert>
      )}
      <footer className="flex items-center gap-2 pt-1 border-t border-outline-variant">
        <span className="text-body-sm text-on-surface-variant">Posted {timeAgo(r.created_at)}</span>
        <div className="ml-auto flex items-center gap-1">
          <ReportButton targetType="REFERRAL" targetId={r.id} reasons={["FAKE_REFERRAL", "SPAM", "MISLEADING", "IMPERSONATION"]} />
          <Link href={`/referrals/${r.id}`} className="h-9 px-3 inline-flex items-center rounded-lg text-[13px] font-semibold text-secondary hover:bg-surface-low">View details</Link>
          <Button variant="primary" className="h-9" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
            {open ? "Hide" : "Request referral"}
          </Button>
        </div>
      </footer>
    </Card>
  );
}

export function ReviewCard({ r }: { r: Review }) {
  return (
    <Card>
      <header className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="font-headline text-title font-semibold">{r.headline}</h3>
          <p className="text-body-sm text-on-surface-variant">
            {r.position_title ?? "Company-wide"} · {r.employment_status === "CURRENT" ? "Current" : "Former"} employee · {r.tenure_label} · {timeAgo(r.created_at)}
          </p>
        </div>
        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-secondary-container text-on-secondary-container">
          <Icon name="star" filled className="text-[15px]" />
          <span className="font-mono text-mono tabular-nums">{r.overall_rating.toFixed(1)}</span>
        </span>
      </header>
      <VerifiedBadge label={r.badge_label} former={r.employment_status === "FORMER"} />
      <div className="grid sm:grid-cols-2 gap-3">
        <div>
          <p className="font-mono text-[11px] uppercase text-success mb-0.5">Pros</p>
          <p className="text-body whitespace-pre-line">{r.pros}</p>
        </div>
        <div>
          <p className="font-mono text-[11px] uppercase text-error mb-0.5">Cons</p>
          <p className="text-body whitespace-pre-line">{r.cons}</p>
        </div>
      </div>
      {r.advice && (
        <p className="text-body text-on-surface-variant">
          <span className="font-semibold text-on-surface">Advice to management: </span>
          {r.advice}
        </p>
      )}
      <details className="text-body-sm">
        <summary className="cursor-pointer text-on-surface-variant">Category ratings</summary>
        <div className="grid grid-cols-2 gap-x-4 gap-y-1 mt-2">
          {RATING_CATEGORIES.map(([k, label]) => (
            <div key={k} className="flex justify-between gap-2">
              <span className="text-on-surface-variant truncate">{label}</span>
              <span className="font-mono tabular-nums">{r[k]}/5</span>
            </div>
          ))}
        </div>
      </details>
      <footer className="flex justify-between items-center pt-1 border-t border-outline-variant">
        <span className="text-body-sm text-on-surface-variant">Reviewer identity is never shown</span>
        <ReportButton targetType="REVIEW" targetId={r.id} />
      </footer>
    </Card>
  );
}

export function RatingBreakdown({ agg }: { agg: AggregateRating }) {
  if (!agg.eligible) {
    return (
      <Alert tone="info">
        Aggregate ratings appear after {agg.min_required} verified reviews ({agg.review_count} so far). This protects reviewer
        anonymity and avoids misleading averages.
      </Alert>
    );
  }
  return (
    <Card as="section">
      <div className="flex items-end justify-between">
        <div>
          <p className="font-mono text-[11px] uppercase text-on-surface-variant">Overall</p>
          <p className="font-headline text-[32px] leading-none font-bold tabular-nums">{agg.overall_average?.toFixed(1)}</p>
        </div>
        <p className="text-body-sm text-on-surface-variant text-right">
          {agg.review_count} verified reviews
          <br />
          {agg.current_employee_count} current · {agg.former_employee_count} former
        </p>
      </div>
      <div className="flex flex-col gap-2">
        {RATING_CATEGORIES.map(([k, label]) => {
          const v = agg.categories?.[k] ?? 0;
          return (
            <div key={k} className="grid grid-cols-[1fr_auto] gap-x-3 items-center">
              <span className="text-body-sm text-on-surface-variant">{label}</span>
              <span className="font-mono text-mono tabular-nums">{v.toFixed(1)}</span>
              <div className="col-span-2 h-1.5 rounded-full bg-surface-container overflow-hidden">
                <div className="h-full bg-secondary rounded-full" style={{ width: `${(v / 5) * 100}%` }} />
              </div>
            </div>
          );
        })}
      </div>
    </Card>
  );
}

const REASON_LABEL: Record<string, string> = {
  FAKE_REFERRAL: "Fake referral",
  SPAM: "Spam",
  MISLEADING: "Misleading",
  IMPERSONATION: "Impersonation",
  HARASSMENT: "Harassment",
};

export function ReportButton({
  targetType,
  targetId,
  reasons = ["SPAM", "MISLEADING", "HARASSMENT", "IMPERSONATION"],
}: {
  targetType: "REFERRAL" | "REVIEW" | "DISCUSSION" | "INTERVIEW";
  targetId: string;
  reasons?: string[];
}) {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState(reasons[0]!);
  const [details, setDetails] = useState("");
  const [state, setState] = useState<{ ok?: boolean; msg?: string }>({});
  if (!user) return null;

  const submit = async () => {
    try {
      await api("/api/reports", { method: "POST", json: { target_type: targetType, target_id: targetId, reason, details } });
      setState({ ok: true, msg: "Reported. Moderators will review it." });
    } catch (e) {
      setState({ ok: false, msg: errText(e) });
    }
  };

  return (
    <>
      <button
        type="button"
        aria-label="Report"
        onClick={() => setOpen(true)}
        className="w-8 h-8 rounded-full inline-flex items-center justify-center text-on-surface-variant hover:bg-surface-low"
      >
        <Icon name="flag" className="text-[18px]" />
      </button>
      {open && (
        <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center" role="dialog" aria-modal="true" aria-label="Report content">
          <button type="button" aria-label="Close" className="absolute inset-0 bg-black/40" onClick={() => setOpen(false)} />
          <div className="relative w-full max-w-md bg-surface-lowest rounded-t-xl sm:rounded-xl p-4 flex flex-col gap-3">
            <h2 className="font-headline text-title font-semibold">Report content</h2>
            {state.ok ? (
              <Alert tone="success">{state.msg}</Alert>
            ) : (
              <>
                <Select value={reason} onChange={(e) => setReason(e.target.value)} aria-label="Reason">
                  {reasons.map((r) => (
                    <option key={r} value={r}>
                      {REASON_LABEL[r] ?? r}
                    </option>
                  ))}
                </Select>
                <Textarea rows={3} placeholder="Details (optional)" value={details} maxLength={1000} onChange={(e) => setDetails(e.target.value)} />
                {state.msg && <Alert>{state.msg}</Alert>}
              </>
            )}
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => { setOpen(false); setState({}); }}>
                {state.ok ? "Done" : "Cancel"}
              </Button>
              {!state.ok && <Button variant="danger" onClick={submit}>Submit report</Button>}
            </div>
          </div>
        </div>
      )}
    </>
  );
}


const DIFF_TONE = { EASY: "success", MEDIUM: "warning", HARD: "error" } as const;

/** Interview experience card, modelled on the ReferLoop AI Studio interviews page. */
export function InterviewCard({ i, showCompany = true }: { i: Interview; showCompany?: boolean }) {
  return (
    <Card className="!p-6 !gap-4">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3.5 min-w-0">
          {showCompany && <Monogram text={i.company_monogram} color={i.company_color} />}
          <div className="min-w-0">
            <h2 className="font-headline text-[17px] font-semibold leading-snug">{i.position_title}</h2>
            <div className="mt-1 flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-[13px] text-on-surface-variant">
              {showCompany && (
                <>
                  <Link href={`/companies/${i.company_slug}`} className="font-medium text-secondary hover:underline">{i.company_name}</Link>
                  <span aria-hidden="true">·</span>
                </>
              )}
              <span>{i.experience_level}</span>
              <span aria-hidden="true">·</span>
              <span>{i.interview_period}</span>
              <span aria-hidden="true">·</span>
              <span className="tabular-nums">{i.rounds_count} rounds</span>
              <span aria-hidden="true">·</span>
              <Badge tone={DIFF_TONE[i.difficulty]}>{DIFFICULTY_LABEL[i.difficulty]}</Badge>
            </div>
          </div>
        </div>
        {i.outcome && (
          <span className="shrink-0 text-[12px] font-medium px-2.5 py-1 rounded-md border border-outline-variant">{OUTCOME_LABEL[i.outcome]}</span>
        )}
      </div>

      <div>
        <p className="text-[12px] font-semibold text-on-surface-variant mb-1">Technical rounds</p>
        <p className="text-[14px] leading-relaxed whitespace-pre-line">{i.technical_summary}</p>
      </div>

      {i.questions_asked.length > 0 && (
        <div>
          <p className="text-[12px] font-semibold text-on-surface-variant mb-1.5">Questions asked</p>
          <ul className="flex flex-col gap-1.5 text-[14px]">
            {i.questions_asked.map((q, n) => (
              <li key={n} className="flex gap-2">
                <span className="font-mono text-[12px] text-outline tabular-nums pt-0.5">{n + 1}.</span>
                <span>{q}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {i.hr_experience && (
        <div>
          <p className="text-[12px] font-semibold text-on-surface-variant mb-1">HR / Hiring manager experience</p>
          <p className="text-[14px] leading-relaxed text-on-surface-variant whitespace-pre-line">{i.hr_experience}</p>
        </div>
      )}

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pt-3 border-t border-outline-variant text-[12px] text-on-surface-variant">
        <span className="min-w-0">{i.topics.length > 0 && <>Topics: {i.topics.join(" · ")}</>}</span>
        <span className="flex items-center gap-1.5 flex-wrap">
          <span className="font-medium text-on-surface">{i.contributor_alias}</span>
          <VerifiedBadge label={i.badge_label} former={i.employment_status === "FORMER"} />
          <span aria-hidden="true">·</span>
          <span>{timeAgo(i.created_at)}</span>
          <ReportButton targetType="INTERVIEW" targetId={i.id} />
        </span>
      </div>
    </Card>
  );
}
