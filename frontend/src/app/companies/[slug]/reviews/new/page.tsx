"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { RequireMembership } from "@/components/RequireMembership";
import { Alert, Button, Card, errText, Field, Icon, Input, PageHeader, Select, Skeleton, Textarea, useLoad } from "@/components/ui";
import { api, RATING_CATEGORIES, type EmploymentStatus, type Position, type RatingKey, type Review } from "@/lib/api";

export default function NewReviewPage() {
  return (
    <Suspense fallback={<Skeleton />}>
      <NewReview />
    </Suspense>
  );
}

const HINTS: Partial<Record<RatingKey, string>> = {
  actual_responsibilities: "Does the work match the job description?",
  work_pressure: "1 = constant pressure · 5 = manageable",
};

function StarInput({ value, onChange, label }: { value: number; onChange: (n: number) => void; label: string }) {
  return (
    <div role="radiogroup" aria-label={label} className="flex gap-1">
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          type="button"
          role="radio"
          aria-checked={value === n}
          aria-label={`${n} of 5`}
          onClick={() => onChange(n)}
          className={`w-9 h-9 rounded inline-flex items-center justify-center ${n <= value ? "text-secondary" : "text-outline"} hover:bg-surface-low`}
        >
          <span className={`material-symbols-outlined ${n <= value ? "icon-filled" : ""} text-[24px]`} aria-hidden="true">star</span>
        </button>
      ))}
    </div>
  );
}

function NewReview() {
  const { slug } = useParams<{ slug: string }>();
  const preset = useSearchParams().get("position_id") ?? "";
  const positions = useLoad(() => api<Position[]>(`/api/companies/${slug}/positions`), [slug]);
  const [positionId, setPositionId] = useState(preset);
  const [status, setStatus] = useState<EmploymentStatus>("CURRENT");
  const [tenure, setTenure] = useState("1-2 years");
  const [text, setText] = useState({ headline: "", pros: "", cons: "", advice: "" });
  const [ratings, setRatings] = useState<Record<RatingKey, number>>(
    Object.fromEntries(RATING_CATEGORIES.map(([k]) => [k, 0])) as Record<RatingKey, number>,
  );
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<Review | null>(null);
  const [busy, setBusy] = useState(false);
  const missing = RATING_CATEGORIES.filter(([k]) => !ratings[k]).length;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (missing) return setError(`Please rate all ${RATING_CATEGORIES.length} categories.`);
    setBusy(true);
    setError(null);
    try {
      setDone(
        await api<Review>(`/api/companies/${slug}/reviews`, {
          method: "POST",
          json: { position_id: positionId || null, employment_status: status, tenure_label: tenure, ...text, advice: text.advice || null, ...ratings },
        }),
      );
    } catch (err) {
      setError(errText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <RequireMembership slug={slug} permission="review.write">
      <PageHeader title="Write an anonymous review" subtitle="Your alias and identity are never shown — only your company badge" />
      {done ? (
        <Card>
          <Alert tone="success">Review published with the “{done.badge_label}” badge. Thanks for helping others decide.</Alert>
          <Link className="text-label font-semibold text-secondary" href={done.position_id ? `/companies/${slug}/positions/${done.position_id}` : `/companies/${slug}?tab=reviews`}>
            View reviews
          </Link>
        </Card>
      ) : (
        <form onSubmit={submit} className="flex flex-col gap-4">
          <Card as="section">
            <Field label="Position" hint="Review a specific role, or leave blank for a company-wide review">
              <Select value={positionId} onChange={(e) => setPositionId(e.target.value)}>
                <option value="">Company-wide</option>
                {positions.data?.map((p) => <option key={p.id} value={p.id}>{p.title}</option>)}
              </Select>
            </Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Employment status">
                <Select value={status} onChange={(e) => setStatus(e.target.value as EmploymentStatus)}>
                  <option value="CURRENT">Current employee</option>
                  <option value="FORMER">Former employee</option>
                </Select>
              </Field>
              <Field label="Tenure">
                <Select value={tenure} onChange={(e) => setTenure(e.target.value)}>
                  {["< 1 year", "1-2 years", "2-4 years", "4-7 years", "7+ years"].map((t) => <option key={t}>{t}</option>)}
                </Select>
              </Field>
            </div>
          </Card>

          <Card as="section">
            <h2 className="font-headline text-title-sm font-semibold">Ratings</h2>
            {RATING_CATEGORIES.map(([k, label]) => (
              <div key={k} className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="text-label font-semibold">{label.replace(" (5 = manageable)", "")}</p>
                  {HINTS[k] && <p className="text-body-sm text-on-surface-variant">{HINTS[k]}</p>}
                </div>
                <StarInput label={label} value={ratings[k]} onChange={(n) => setRatings((r) => ({ ...r, [k]: n }))} />
              </div>
            ))}
          </Card>

          <Card as="section">
            <Field label="Headline">
              <Input required minLength={5} maxLength={160} value={text.headline} onChange={(e) => setText({ ...text, headline: e.target.value })} placeholder="Summarise your experience" />
            </Field>
            <Field label="Pros">
              <Textarea required minLength={10} maxLength={2000} value={text.pros} onChange={(e) => setText({ ...text, pros: e.target.value })} />
            </Field>
            <Field label="Cons">
              <Textarea required minLength={10} maxLength={2000} value={text.cons} onChange={(e) => setText({ ...text, cons: e.target.value })} />
            </Field>
            <Field label="Advice to management (optional)">
              <Textarea rows={2} maxLength={1000} value={text.advice} onChange={(e) => setText({ ...text, advice: e.target.value })} />
            </Field>
            <p className="text-body-sm text-on-surface-variant">
              Avoid details that could identify you or colleagues (names, small team specifics). Reviews are moderated.
            </p>
          </Card>
          {error && <Alert>{error}</Alert>}
          <Button type="submit" disabled={busy} className="h-11">
            <Icon name="send" className="text-[18px]" /> {busy ? "Publishing…" : "Publish anonymously"}
          </Button>
        </form>
      )}
    </RequireMembership>
  );
}
