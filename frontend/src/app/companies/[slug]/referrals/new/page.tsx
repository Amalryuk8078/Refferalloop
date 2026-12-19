"use client";

import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { RequireMembership } from "@/components/RequireMembership";
import { Alert, Button, Card, errText, Field, Icon, Input, PageHeader, Select, Textarea, useLoad } from "@/components/ui";
import { api, type Position, type Referral } from "@/lib/api";

export default function NewReferral() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const positions = useLoad(() => api<Position[]>(`/api/companies/${slug}/positions`), [slug]);
  const [f, setF] = useState({
    position_id: "",
    title: "",
    department: "",
    location: "",
    experience_required: "",
    work_arrangement: "Hybrid",
    job_code: "",
    description: "",
    application_instructions: "",
    expires_in_days: 30,
  });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setF((s) => ({ ...s, [k]: k === "expires_in_days" ? Number(e.target.value) : e.target.value }));

  const pickPosition = (id: string) => {
    const p = positions.data?.find((x) => x.id === id);
    setF((s) => ({
      ...s,
      position_id: id,
      ...(p && { title: s.title || p.title, department: s.department || p.department, experience_required: s.experience_required || p.required_experience }),
    }));
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api<Referral>(`/api/companies/${slug}/referrals`, {
        method: "POST",
        json: { ...f, position_id: f.position_id || null, job_code: f.job_code || null },
      });
      router.push(`/companies/${slug}?tab=referrals`);
    } catch (err) {
      setError(errText(err));
      setBusy(false);
    }
  };

  return (
    <RequireMembership slug={slug} permission="referral.publish">
      <PageHeader title="Publish a referral" subtitle="Visible with your company badge and public alias — never your email" />
      <form onSubmit={submit} className="flex flex-col gap-4">
        <Card as="section">
          <Field label="Link to a position (optional)">
            <Select value={f.position_id} onChange={(e) => pickPosition(e.target.value)}>
              <option value="">Not linked</option>
              {positions.data?.map((p) => <option key={p.id} value={p.id}>{p.title}</option>)}
            </Select>
          </Field>
          <Field label="Role title">
            <Input required minLength={4} maxLength={160} value={f.title} onChange={set("title")} />
          </Field>
          <div className="grid sm:grid-cols-2 gap-3">
            <Field label="Department"><Input required minLength={2} maxLength={80} value={f.department} onChange={set("department")} /></Field>
            <Field label="Location"><Input required minLength={2} maxLength={100} value={f.location} onChange={set("location")} placeholder="Chennai / Remote" /></Field>
            <Field label="Experience"><Input required maxLength={60} value={f.experience_required} onChange={set("experience_required")} placeholder="3-6 years" /></Field>
            <Field label="Work arrangement">
              <Select value={f.work_arrangement} onChange={set("work_arrangement")}>
                {["Hybrid", "Remote", "Onsite"].map((w) => <option key={w}>{w}</option>)}
              </Select>
            </Field>
            <Field label="Internal job code (optional)"><Input maxLength={60} value={f.job_code} onChange={set("job_code")} /></Field>
            <Field label="Open for">
              <Select value={f.expires_in_days} onChange={set("expires_in_days")}>
                {[7, 14, 30, 60, 90].map((d) => <option key={d} value={d}>{d} days</option>)}
              </Select>
            </Field>
          </div>
        </Card>
        <Card as="section">
          <Field label="Description"><Textarea required minLength={15} maxLength={2500} value={f.description} onChange={set("description")} /></Field>
          <Field label="How candidates should apply" hint="Don't include your personal or work email here.">
            <Textarea required minLength={10} maxLength={1000} rows={3} value={f.application_instructions} onChange={set("application_instructions")} />
          </Field>
        </Card>
        {error && <Alert>{error}</Alert>}
        <Button type="submit" disabled={busy} className="h-11">
          <Icon name="handshake" className="text-[18px]" /> {busy ? "Publishing…" : "Publish referral"}
        </Button>
      </form>
    </RequireMembership>
  );
}
