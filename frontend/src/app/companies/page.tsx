"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { Alert, Card, Chip, ChipRow, Empty, Icon, Input, Monogram, PageHeader, RatingPill, Skeleton, Stat, useLoad } from "@/components/ui";
import { api, type CompanyCard } from "@/lib/api";

export default function CompanyDirectory() {
  const [q, setQ] = useState("");
  const [debounced, setDebounced] = useState("");
  const [industry, setIndustry] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setDebounced(q), 250);
    return () => clearTimeout(t);
  }, [q]);

  const { data, error, loading } = useLoad(
    () => api<CompanyCard[]>(`/api/companies${debounced.trim() ? `?q=${encodeURIComponent(debounced.trim())}` : ""}`),
    [debounced],
  );
  const industries = useMemo(() => Array.from(new Set((data ?? []).map((c) => c.industry))).sort(), [data]);
  const shown = (data ?? []).filter((c) => !industry || c.industry === industry);

  return (
    <>
      <PageHeader title="Companies" subtitle="Positions, salary insights, reviews, and interview questions organized by company." />
      <label className="relative">
        <span className="sr-only">Search companies</span>
        <Icon name="search" className="absolute left-3 top-1/2 -translate-y-1/2 text-[20px] text-outline" />
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search companies" className="pl-10" />
      </label>
      <ChipRow label="Industry">
        <Chip active={!industry} onClick={() => setIndustry("")}>All companies</Chip>
        {industries.map((i) => (
          <Chip key={i} active={industry === i} onClick={() => setIndustry(i)}>{i}</Chip>
        ))}
      </ChipRow>
      {error && <Alert>{error}</Alert>}
      {loading && !data ? (
        <Skeleton />
      ) : shown.length === 0 ? (
        <Empty icon="domain" title="No companies found" />
      ) : (
        <section aria-label="Companies" className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {shown.map((c) => (
            <Link key={c.id} href={`/companies/${c.slug}`} className="block rounded-xl hover:ring-2 hover:ring-outline-variant [&>article]:h-full">
              <Card>
                <header className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-3 min-w-0">
                    <Monogram text={c.logo_monogram} color={c.brand_color} />
                    <div className="min-w-0">
                      <h2 className="font-headline text-title font-semibold truncate">{c.name}</h2>
                      <p className="text-body-sm text-on-surface-variant">
                        {c.industry} · {c.published_review_count} verified reviews
                        {c.parent_company_name && ` · part of ${c.parent_company_name}`}
                      </p>
                    </div>
                  </div>
                  <RatingPill value={c.overall_rating} />
                </header>
                <div className="grid grid-cols-3 gap-2 p-2 rounded bg-surface-low">
                  <Stat label="WLB" value={c.work_life_balance_rating != null ? `${c.work_life_balance_rating.toFixed(1)}/5` : "—"} />
                  <Stat label="Verified" value={c.verified_contributor_count} />
                  <Stat label="Referrals" value={`${c.active_referral_count} open`} accent />
                </div>
                {c.top_positions.length > 0 && (
                  <div className="flex flex-wrap gap-2">
                    {c.top_positions.map((p) => (
                      <span key={p.id} className="px-2.5 py-0.5 rounded-full border border-outline-variant font-mono text-[12px]">
                        {p.title}
                        {p.rating != null && ` (${p.rating.toFixed(1)})`}
                      </span>
                    ))}
                  </div>
                )}
              </Card>
            </Link>
          ))}
        </section>
      )}
    </>
  );
}
