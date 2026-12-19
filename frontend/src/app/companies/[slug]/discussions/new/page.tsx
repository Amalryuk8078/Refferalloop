"use client";

import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { RequireMembership } from "@/components/RequireMembership";
import { Alert, Button, Card, Chip, ChipRow, errText, Field, Icon, Input, PageHeader, Select, Skeleton, Textarea, useLoad } from "@/components/ui";
import { api, type Discussion, type DiscussionCategory, type Position } from "@/lib/api";

const CATS: { key: DiscussionCategory; label: string; placeholder: string }[] = [
  { key: "DISCUSSION", label: "Discussion", placeholder: "Ask or share something with the community" },
  { key: "INTERVIEW_QUESTION", label: "Technical question", placeholder: "The question, context, and a good approach" },
  { key: "SALARY_INSIGHT", label: "Salary insight", placeholder: "Role, level, location, components (fixed/variable/stock)…" },
];

export default function NewDiscussionPage() {
  return (
    <Suspense fallback={<Skeleton />}>
      <NewDiscussion />
    </Suspense>
  );
}

function NewDiscussion() {
  const { slug } = useParams<{ slug: string }>();
  const sp = useSearchParams();
  const router = useRouter();
  const initialCat = (CATS.find((c) => c.key === sp.get("category"))?.key ?? "DISCUSSION") as DiscussionCategory;
  const positions = useLoad(() => api<Position[]>(`/api/companies/${slug}/positions`), [slug]);
  const [category, setCategory] = useState<DiscussionCategory>(initialCat);
  const [f, setF] = useState({ position_id: sp.get("position_id") ?? "", title: "", body: "", salary_amount_text: "", interview_outcome: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const cat = CATS.find((c) => c.key === category)!;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const d = await api<Discussion>(`/api/companies/${slug}/discussions`, {
        method: "POST",
        json: {
          category,
          position_id: f.position_id || null,
          title: f.title,
          body: f.body,
          salary_amount_text: category === "SALARY_INSIGHT" ? f.salary_amount_text : null,
        },
      });
      router.push(`/companies/${slug}/discussions/${d.id}`);
    } catch (err) {
      setError(errText(err));
      setBusy(false);
    }
  };

  return (
    <RequireMembership slug={slug} permission="discussion.post">
      <PageHeader title="New post" subtitle="Shown with your alias and company badge" />
      <p className="text-body text-on-surface-variant">Sharing a full interview experience? <a className="text-secondary font-semibold underline" href={`/companies/${slug}/interviews/new`}>Use the interview form</a>.</p>
      <ChipRow label="Post type">
        {CATS.map((c) => <Chip key={c.key} active={category === c.key} onClick={() => setCategory(c.key)}>{c.label}</Chip>)}
      </ChipRow>
      <form onSubmit={submit} className="flex flex-col gap-4">
        <Card as="section">
          <Field label="Related position (optional)">
            <Select value={f.position_id} onChange={(e) => setF({ ...f, position_id: e.target.value })}>
              <option value="">None</option>
              {positions.data?.map((p) => <option key={p.id} value={p.id}>{p.title}</option>)}
            </Select>
          </Field>
          <Field label="Title">
            <Input required minLength={5} maxLength={180} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
          </Field>
          {category === "SALARY_INSIGHT" && (
            <Field label="Salary figure or range" hint="e.g. ₹9–12 LPA fixed + 10% variable">
              <Input required maxLength={100} value={f.salary_amount_text} onChange={(e) => setF({ ...f, salary_amount_text: e.target.value })} />
            </Field>
          )}
          <Field label="Details">
            <Textarea required minLength={10} maxLength={4000} rows={7} placeholder={cat.placeholder} value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} />
          </Field>
        </Card>
        {error && <Alert>{error}</Alert>}
        <Button type="submit" disabled={busy} className="h-11">
          <Icon name="send" className="text-[18px]" /> {busy ? "Posting…" : "Post"}
        </Button>
      </form>
    </RequireMembership>
  );
}
