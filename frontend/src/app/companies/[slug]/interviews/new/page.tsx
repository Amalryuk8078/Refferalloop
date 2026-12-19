"use client";

import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { RequireMembership } from "@/components/RequireMembership";
import { Alert, Button, Card, errText, Field, Icon, Input, PageHeader, Select, Skeleton, Textarea, useLoad } from "@/components/ui";
import { api, type Difficulty, type Interview, type InterviewOutcome, type Position } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function ShareInterviewPage() {
  return (
    <Suspense fallback={<Skeleton />}>
      <ShareInterview />
    </Suspense>
  );
}

function currentPeriod() {
  return new Date().toLocaleDateString("en-US", { month: "short", year: "numeric" });
}

function ShareInterview() {
  const { slug } = useParams<{ slug: string }>();
  const sp = useSearchParams();
  const router = useRouter();
  const { user } = useAuth();
  const verified = user?.memberships.filter((m) => m.status === "VERIFIED") ?? [];
  const positions = useLoad(() => api<Position[]>(`/api/companies/${slug}/positions`), [slug]);
  const [f, setF] = useState({
    position_id: sp.get("position_id") ?? "",
    position_title: "",
    experience_level: "2-5 years",
    interview_period: currentPeriod(),
    rounds_count: "3",
    difficulty: "MEDIUM" as Difficulty,
    outcome: "" as InterviewOutcome | "",
    topics: "",
    questions: "",
    technical_summary: "",
    hr_experience: "",
  });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setF((s) => ({ ...s, [k]: e.target.value }));
  const linked = positions.data?.find((p) => p.id === f.position_id);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api<Interview>(`/api/companies/${slug}/interviews`, {
        method: "POST",
        json: {
          position_id: f.position_id || null,
          position_title: linked?.title ?? f.position_title,
          experience_level: f.experience_level,
          interview_period: f.interview_period,
          rounds_count: Number(f.rounds_count) || 1,
          difficulty: f.difficulty,
          outcome: f.outcome || null,
          topics: f.topics.split(",").map((t) => t.trim()).filter(Boolean),
          questions_asked: f.questions.split("\n").map((t) => t.trim()).filter(Boolean),
          technical_summary: f.technical_summary,
          hr_experience: f.hr_experience || null,
        },
      });
      router.push("/interviews");
    } catch (err) {
      setError(errText(err));
      setBusy(false);
    }
  };

  return (
    <div className="max-w-3xl flex flex-col gap-5">
      <PageHeader title="Share an interview experience" subtitle="Help candidates prepare with real rounds, questions, and practical takeaways." />
      <RequireMembership slug={slug} permission="interview.share">
        <form onSubmit={submit} className="flex flex-col gap-4">
          <Card as="section">
            <div className="grid sm:grid-cols-2 gap-3">
              <Field label="Company">
                <Select value={slug} onChange={(e) => router.replace(`/companies/${e.target.value}/interviews/new`)}>
                  {verified.map((m) => <option key={m.id} value={m.company_slug}>{m.company_name}</option>)}
                </Select>
              </Field>
              <Field label="Position">
                <Select value={f.position_id} onChange={set("position_id")}>
                  <option value="">Other (type below)</option>
                  {positions.data?.map((p) => <option key={p.id} value={p.id}>{p.title}</option>)}
                </Select>
              </Field>
            </div>
            {!f.position_id && (
              <Field label="Position title">
                <Input required minLength={2} maxLength={120} placeholder="e.g., Backend Engineer" value={f.position_title} onChange={set("position_title")} />
              </Field>
            )}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <Field label="Experience">
                <Input required maxLength={60} value={f.experience_level} onChange={set("experience_level")} />
              </Field>
              <Field label="Period">
                <Input required maxLength={40} value={f.interview_period} onChange={set("interview_period")} />
              </Field>
              <Field label="Rounds">
                <Input type="number" min={1} max={10} required value={f.rounds_count} onChange={set("rounds_count")} />
              </Field>
              <Field label="Difficulty">
                <Select value={f.difficulty} onChange={set("difficulty")}>
                  <option value="EASY">Easy</option>
                  <option value="MEDIUM">Medium</option>
                  <option value="HARD">Hard</option>
                </Select>
              </Field>
            </div>
            <div className="grid sm:grid-cols-2 gap-3">
              <Field label="Technical topics" hint="Comma-separated">
                <Input placeholder="DSA, SQL, System Design" value={f.topics} onChange={set("topics")} />
              </Field>
              <Field label="Outcome (optional)">
                <Select value={f.outcome} onChange={set("outcome")}>
                  <option value="">Prefer not to say</option>
                  <option value="OFFER">Offer received</option>
                  <option value="PENDING">Pending</option>
                  <option value="REJECTED">Rejected</option>
                  <option value="WITHDREW">Withdrew</option>
                </Select>
              </Field>
            </div>
          </Card>
          <Card as="section">
            <Field label="Questions asked (one per line)">
              <Textarea rows={4} placeholder={"Design a rate limiter...\nExplain PostgreSQL indexing..."} value={f.questions} onChange={set("questions")} />
            </Field>
            <Field label="Technical rounds summary">
              <Textarea required minLength={20} maxLength={3000} rows={4} placeholder="What did interviewers focus on?" value={f.technical_summary} onChange={set("technical_summary")} />
            </Field>
            <Field label="HR / Hiring manager round (optional)">
              <Textarea rows={2} maxLength={1500} placeholder="Timeline, team fit questions, offer clarity..." value={f.hr_experience} onChange={set("hr_experience")} />
            </Field>
            <p className="text-body-sm text-on-surface-variant flex items-center gap-1.5">
              <Icon name="lock" className="text-[16px]" /> Shown with your alias and company badge. Your work email is never displayed.
            </p>
          </Card>
          {error && <Alert>{error}</Alert>}
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => router.back()}>Cancel</Button>
            <Button type="submit" disabled={busy}>{busy ? "Submitting…" : "Submit experience"}</Button>
          </div>
        </form>
      </RequireMembership>
    </div>
  );
}
