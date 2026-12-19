"use client";

import { useEffect, useState } from "react";
import { InterviewCard } from "@/components/cards";
import { Alert, Button, ButtonLink, Card, Empty, Icon, Input, PageHeader, Select, Skeleton, useLoad } from "@/components/ui";
import { api, type CompanyCard, type Interview } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function InterviewsPage() {
  const { user } = useAuth();
  const [q, setQ] = useState("");
  const [debounced, setDebounced] = useState("");
  const [company, setCompany] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [topic, setTopic] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setDebounced(q), 250);
    return () => clearTimeout(t);
  }, [q]);

  const params = new URLSearchParams();
  if (debounced.trim()) params.set("q", debounced.trim());
  if (company) params.set("company", company);
  if (difficulty) params.set("difficulty", difficulty);
  if (topic) params.set("topic", topic);
  const qs = params.toString();

  const companies = useLoad(() => api<CompanyCard[]>("/api/companies"), []);
  const topics = useLoad(() => api<string[]>("/api/interviews/topics"), []);
  const list = useLoad(() => api<Interview[]>(`/api/interviews${qs ? `?${qs}` : ""}`), [qs]);
  const canShare = (user?.memberships.filter((m) => m.status === "VERIFIED").length ?? 0) > 0;
  const reset = () => {
    setQ("");
    setCompany("");
    setDifficulty("");
    setTopic("");
  };

  return (
    <div className="max-w-4xl flex flex-col gap-5">
      <PageHeader
        title="Interview Experiences"
        subtitle="Real interview rounds, technical questions, HR notes and difficulty ratings from verified employees."
        action={
          <ButtonLink href={canShare ? "/interviews/new" : user ? "/verify" : "/login?next=/interviews/new"} className="shrink-0">
            <Icon name="add" className="text-[18px]" /> Share experience
          </ButtonLink>
        }
      />

      <Card className="!p-4 !gap-3 sm:!flex-row sm:items-center">
        <label className="relative flex-1 min-w-0">
          <span className="sr-only">Filter by position or company</span>
          <Icon name="search" className="absolute left-3 top-1/2 -translate-y-1/2 text-[18px] text-outline" />
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filter by position..." className="pl-9 !py-2" />
        </label>
        <div className="grid grid-cols-3 gap-2 sm:flex sm:gap-3">
          <Select aria-label="Filter by company" value={company} onChange={(e) => setCompany(e.target.value)} className="!py-2">
            <option value="">All companies</option>
            {companies.data?.map((c) => <option key={c.id} value={c.slug}>{c.name}</option>)}
          </Select>
          <Select aria-label="Filter by difficulty" value={difficulty} onChange={(e) => setDifficulty(e.target.value)} className="!py-2">
            <option value="">All difficulties</option>
            <option value="EASY">Easy</option>
            <option value="MEDIUM">Medium</option>
            <option value="HARD">Hard</option>
          </Select>
          <Select aria-label="Filter by topic" value={topic} onChange={(e) => setTopic(e.target.value)} className="!py-2">
            <option value="">All topics</option>
            {topics.data?.map((t) => <option key={t} value={t}>{t}</option>)}
          </Select>
        </div>
      </Card>

      {list.error && <Alert>{list.error}</Alert>}
      {list.loading && !list.data ? (
        <Skeleton rows={3} />
      ) : list.data && list.data.length === 0 ? (
        <Empty icon="record_voice_over" title="No interview reports match">
          <p>Adjust your filters or contribute your own recent interview experience.</p>
          <Button variant="outline" className="mt-3" onClick={reset}>Reset filters</Button>
        </Empty>
      ) : (
        <section aria-label="Interview experiences" className="flex flex-col gap-4">
          {list.data?.map((i) => <InterviewCard key={i.id} i={i} />)}
        </section>
      )}
    </div>
  );
}
