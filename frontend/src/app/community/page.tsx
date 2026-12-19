"use client";

import Link from "next/link";
import { useState } from "react";
import { DiscussionCard } from "@/components/cards";
import { Alert, ButtonLink, Chip, ChipRow, Empty, Icon, PageHeader, SideCard, Skeleton, useLoad, WithSidebar } from "@/components/ui";
import { api, type CompanyCard, type Discussion } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const FILTERS = [
  { key: "", label: "Latest" },
  { key: "top", label: "Top" },
  { key: "DISCUSSION", label: "Discussions" },
  { key: "INTERVIEW_QUESTION", label: "Tech questions" },
  { key: "SALARY_INSIGHT", label: "Salaries" },
];

export default function CommunityPage() {
  const { user } = useAuth();
  const [filter, setFilter] = useState("");
  const qs = filter === "top" ? "?sort=top" : filter ? `?category=${filter}` : "";
  const feed = useLoad(() => api<Discussion[]>(`/api/feed${qs}`), [qs, user?.id]);
  const verified = user?.memberships.some((m) => m.status === "VERIFIED");

  return (
    <WithSidebar aside={<CommunityAside />}>
      <PageHeader
        title="Community"
        subtitle="Anonymous discussions from verified employees about culture, promotions, pay and interviews."
        action={
          verified ? (
            <ButtonLink href="/interviews/new" variant="outline" className="shrink-0">
              <Icon name="record_voice_over" className="text-[18px]" /> Share interview
            </ButtonLink>
          ) : undefined
        }
      />
      <ChipRow label="Feed filters">
        {FILTERS.map((f) => (
          <Chip key={f.key} active={filter === f.key} onClick={() => setFilter(f.key)}>
            {f.label}
          </Chip>
        ))}
      </ChipRow>
      {feed.error && <Alert>{feed.error}</Alert>}
      {feed.loading && !feed.data ? (
        <Skeleton />
      ) : feed.data && feed.data.length === 0 ? (
        <Empty icon="forum" title="Nothing here yet">Be the first verified employee to post in this category.</Empty>
      ) : (
        <section aria-label="Discussions" className="flex flex-col gap-4">
          {feed.data?.map((d) => (
            <DiscussionCard
              key={d.id}
              d={d}
              showCompany
              onChange={(nd) => feed.setData((all) => all?.map((x) => (x.id === nd.id ? { ...nd, company_name: x.company_name } : x)) ?? null)}
            />
          ))}
        </section>
      )}
    </WithSidebar>
  );
}

function CommunityAside() {
  const companies = useLoad(() => api<CompanyCard[]>("/api/companies"), []);
  const top = [...(companies.data ?? [])].sort((a, b) => b.discussion_count - a.discussion_count).slice(0, 6);
  return (
    <>
      <SideCard title="Company communities" action={<Link href="/companies" className="text-[12px] font-medium text-secondary hover:underline">View all</Link>}>
        <ul className="flex flex-col -mx-2">
          {top.map((c) => (
            <li key={c.id}>
              <Link href={`/companies/${c.slug}?tab=discussions`} className="flex items-center justify-between gap-2 px-2 py-2 rounded-lg hover:bg-surface-low">
                <span className="text-[14px] font-medium truncate">{c.name}</span>
                <span className="text-[12px] text-on-surface-variant tabular-nums">{c.discussion_count} posts</span>
              </Link>
            </li>
          ))}
        </ul>
      </SideCard>
      <SideCard title="Posting rules">
        <ul className="flex flex-col gap-2 text-body text-on-surface-variant">
          <li className="flex gap-2"><Icon name="verified" className="text-[16px] text-secondary mt-0.5" /> Only verified employees can post in their company community.</li>
          <li className="flex gap-2"><Icon name="lock" className="text-[16px] text-secondary mt-0.5" /> Your alias is shown; your work email never is.</li>
          <li className="flex gap-2"><Icon name="flag" className="text-[16px] text-secondary mt-0.5" /> Report spam, fake referrals or harassment; moderators review every report.</li>
        </ul>
      </SideCard>
    </>
  );
}
