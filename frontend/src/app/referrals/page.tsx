"use client";

import { useEffect, useState } from "react";
import { ReferralCard } from "@/components/cards";
import { Alert, Chip, ChipRow, Empty, Icon, Input, PageHeader, Skeleton, useLoad } from "@/components/ui";
import { api, type Referral } from "@/lib/api";

const ARRANGEMENTS = ["", "Remote", "Hybrid", "Onsite"];

export default function ReferralMarketplace() {
  const [arrangement, setArrangement] = useState("");
  const [q, setQ] = useState("");
  const [debounced, setDebounced] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setDebounced(q), 300);
    return () => clearTimeout(t);
  }, [q]);

  const params = new URLSearchParams();
  if (debounced.trim()) params.set("q", debounced.trim());
  if (arrangement) params.set("work_arrangement", arrangement);
  const qs = params.toString();
  const { data, error, loading } = useLoad(() => api<Referral[]>(`/api/referrals${qs ? `?${qs}` : ""}`), [qs]);

  return (
    <div className="max-w-4xl flex flex-col gap-4">
      <PageHeader title="Employee referrals" subtitle="Open opportunities published by current verified employees. Free and anonymous." />
      <label className="relative">
        <span className="sr-only">Search referrals</span>
        <Icon name="search" className="absolute left-3 top-1/2 -translate-y-1/2 text-[20px] text-outline" />
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search role, skill or company" className="pl-10" />
      </label>
      <ChipRow label="Work arrangement">
        {ARRANGEMENTS.map((a) => (
          <Chip key={a || "all"} active={arrangement === a} onClick={() => setArrangement(a)}>
            {a || "All open"}
          </Chip>
        ))}
      </ChipRow>
      {error && <Alert>{error}</Alert>}
      {loading && !data ? (
        <Skeleton />
      ) : data && data.length === 0 ? (
        <Empty icon="handshake" title="No open referrals match">Try another filter or check back soon.</Empty>
      ) : (
        <section aria-label="Referral opportunities" className="flex flex-col gap-3">
          {data?.map((r) => <ReferralCard key={r.id} r={r} />)}
        </section>
      )}
    </div>
  );
}
