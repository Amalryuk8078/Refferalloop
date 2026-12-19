"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { RequireMembership } from "@/components/RequireMembership";
import { Alert, Button, Card, errText, Field, Icon, Input, PageHeader, Select, Skeleton, Textarea } from "@/components/ui";
import { api, type Position, type PositionRevision } from "@/lib/api";

const EMPTY = {
  title: "",
  department: "",
  required_experience: "",
  technical_skills: "",
  responsibilities: "",
  interview_process: "",
  salary_range: "Not disclosed",
  work_arrangement: "Hybrid",
  career_progression: "",
  change_summary: "",
};

export default function SuggestPositionPage() {
  return (
    <Suspense fallback={<Skeleton />}>
      <SuggestPosition />
    </Suspense>
  );
}

function SuggestPosition() {
  const { slug } = useParams<{ slug: string }>();
  const positionId = useSearchParams().get("position_id");
  const [form, setForm] = useState(EMPTY);
  const [loaded, setLoaded] = useState(!positionId);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<PositionRevision | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!positionId) return;
    api<Position>(`/api/companies/${slug}/positions/${positionId}`)
      .then((p) =>
        setForm({
          ...EMPTY,
          title: p.title,
          department: p.department,
          required_experience: p.required_experience,
          technical_skills: p.technical_skills.join(", "),
          responsibilities: p.responsibilities,
          interview_process: p.interview_process,
          salary_range: p.salary_range,
          work_arrangement: p.work_arrangement,
          career_progression: p.career_progression,
        }),
      )
      .catch((e) => setError(errText(e)))
      .finally(() => setLoaded(true));
  }, [slug, positionId]);

  const set = (k: keyof typeof EMPTY) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.value }));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await api<PositionRevision>(`/api/companies/${slug}/positions/suggestions`, {
        method: "POST",
        json: {
          ...form,
          position_id: positionId,
          technical_skills: form.technical_skills.split(",").map((s) => s.trim()).filter(Boolean),
        },
      });
      setDone(res);
    } catch (err) {
      setError(errText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <RequireMembership slug={slug} permission="position.suggest">
      <PageHeader
        title={positionId ? "Suggest a position update" : "Add a new position"}
        subtitle="Structured details are reviewed by moderators before publishing"
      />
      {done ? (
        <Card>
          <Alert tone="success">
            Submitted for moderation. Your {done.change_type === "CREATE" ? "new position" : "update"} will appear once approved, as a new
            version attributed to your “{done.badge_label}” badge.
          </Alert>
          <Link href={`/companies/${slug}?tab=positions`} className="text-label font-semibold text-secondary">Back to positions</Link>
        </Card>
      ) : !loaded ? (
        <Skeleton />
      ) : (
        <form onSubmit={submit} className="flex flex-col gap-4">
          <Card as="section">
            <h2 className="font-headline text-title-sm font-semibold">Role basics</h2>
            <Field label="Job title">
              <Input required minLength={2} maxLength={120} value={form.title} onChange={set("title")} placeholder="Python Backend Developer" />
            </Field>
            <div className="grid sm:grid-cols-2 gap-3">
              <Field label="Department">
                <Input required minLength={2} maxLength={80} value={form.department} onChange={set("department")} placeholder="Engineering" />
              </Field>
              <Field label="Required experience">
                <Input required maxLength={60} value={form.required_experience} onChange={set("required_experience")} placeholder="2-5 years" />
              </Field>
              <Field label="Work arrangement">
                <Select value={form.work_arrangement} onChange={set("work_arrangement")}>
                  {["Hybrid", "Remote", "Onsite"].map((w) => <option key={w}>{w}</option>)}
                </Select>
              </Field>
              <Field label="Salary range (if known)">
                <Input maxLength={100} value={form.salary_range} onChange={set("salary_range")} placeholder="₹8–14 LPA" />
              </Field>
            </div>
            <Field label="Technical skills" hint="Comma-separated, up to 20">
              <Input value={form.technical_skills} onChange={set("technical_skills")} placeholder="Python, FastAPI, PostgreSQL" />
            </Field>
          </Card>
          <Card as="section">
            <h2 className="font-headline text-title-sm font-semibold">What the job is really like</h2>
            <Field label="Responsibilities">
              <Textarea required minLength={10} maxLength={2000} value={form.responsibilities} onChange={set("responsibilities")} />
            </Field>
            <Field label="Interview process">
              <Textarea required minLength={10} maxLength={2000} value={form.interview_process} onChange={set("interview_process")} placeholder="Online test → technical → managerial → HR" />
            </Field>
            <Field label="Career progression">
              <Textarea required minLength={5} maxLength={1000} rows={2} value={form.career_progression} onChange={set("career_progression")} />
            </Field>
          </Card>
          <Card as="section">
            <Field label="Summary of your change" hint="Helps moderators review quickly">
              <Input required minLength={5} maxLength={280} value={form.change_summary} onChange={set("change_summary")} placeholder="Added interview rounds and updated salary band" />
            </Field>
          </Card>
          {error && <Alert>{error}</Alert>}
          <Button type="submit" disabled={busy} className="h-11">
            <Icon name="send" className="text-[18px]" /> {busy ? "Submitting…" : "Submit for review"}
          </Button>
        </form>
      )}
    </RequireMembership>
  );
}
