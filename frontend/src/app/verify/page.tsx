"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { Alert, Button, Card, errText, Field, Icon, Input, PageHeader, Select, Skeleton, Textarea, useLoad, VerifiedBadge } from "@/components/ui";
import { api, type CompanyCard, type EmploymentStatus, type Membership, type VerificationInitiateResponse } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function VerifyPage() {
  return (
    <Suspense fallback={<Skeleton />}>
      <Verify />
    </Suspense>
  );
}

function Steps({ step }: { step: 1 | 2 | 3 }) {
  const labels = ["Company & email", "Confirm", "Badge issued"];
  return (
    <ol className="grid grid-cols-3 gap-2" aria-label="Verification steps">
      {labels.map((l, i) => (
        <li key={l} className="flex flex-col gap-1">
          <span className={`h-1 rounded-full ${i < step ? "bg-secondary" : "bg-surface-container"}`} />
          <span className={`text-body-sm ${i + 1 === step ? "font-semibold" : "text-on-surface-variant"}`}>{l}</span>
        </li>
      ))}
    </ol>
  );
}

function Verify() {
  const { user, loading, refresh } = useAuth();
  const router = useRouter();
  const preset = useSearchParams().get("company") ?? "";
  const companies = useLoad(() => api<CompanyCard[]>("/api/companies"), []);
  const [slug, setSlug] = useState(preset);
  const [email, setEmail] = useState("");
  const [status, setStatus] = useState<EmploymentStatus>("CURRENT");
  const [evidence, setEvidence] = useState("");
  const [needEvidence, setNeedEvidence] = useState(false);
  const [pending, setPending] = useState<VerificationInitiateResponse | null>(null);
  const [otp, setOtp] = useState("");
  const [issued, setIssued] = useState<Membership | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!loading && !user) router.replace("/login?next=/verify");
  }, [loading, user, router]);

  const company = companies.data?.find((c) => c.slug === slug);
  const showEvidence = needEvidence || status === "FORMER";

  const initiate = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await api<VerificationInitiateResponse>("/api/verifications/initiate", {
        method: "POST",
        json: { company_slug: slug, work_email: email, employment_status: status, evidence_note: evidence || null },
      });
      setPending(res);
      setEmail(""); // drop the work email from memory once submitted
    } catch (err) {
      const msg = errText(err);
      if (/evidence note/i.test(msg)) setNeedEvidence(true);
      setError(msg);
    } finally {
      setBusy(false);
    }
  };

  const confirm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pending) return;
    setBusy(true);
    setError(null);
    try {
      const m = await api<Membership>("/api/verifications/confirm", { method: "POST", json: { request_id: pending.request_id, otp_code: otp } });
      setIssued(m);
      await refresh();
    } catch (err) {
      setError(errText(err));
    } finally {
      setBusy(false);
    }
  };

  if (!user) return <Skeleton />;

  return (
    <>
      <PageHeader title="Verify your employer" subtitle="One verification per company. Your work email is never shown to anyone." />
      <Steps step={issued ? 3 : pending ? 2 : 1} />

      {issued ? (
        <Card>
          <div className="flex flex-col items-center text-center gap-2 py-4">
            <span className="w-14 h-14 rounded-full bg-secondary-container text-on-secondary-container flex items-center justify-center">
              <Icon name="verified" filled className="text-[32px]" />
            </span>
            <VerifiedBadge label={issued.badge_label} />
            <p className="text-body text-on-surface-variant">
              Valid until {issued.expires_at ? new Date(issued.expires_at).toLocaleDateString() : "—"}. You'll be asked to re-verify to keep contributing.
            </p>
          </div>
          <Link href={`/companies/${issued.company_slug}`} className="h-10 rounded bg-primary text-on-primary font-semibold inline-flex items-center justify-center">
            Open {issued.company_name} community
          </Link>
        </Card>
      ) : pending ? (
        pending.method === "MANUAL" ? (
          <Card>
            <Alert tone="warning">
              <p className="font-semibold">Manual review required</p>
              <p>{pending.ambiguity_reason ?? pending.message}</p>
            </Alert>
            <p className="text-body text-on-surface-variant">
              A moderator will review your request for {pending.company_name}. You'll see the result in your profile's verification history.
            </p>
            <Link href="/profile" className="text-label font-semibold text-secondary">Go to profile</Link>
          </Card>
        ) : (
          <Card>
            <p className="text-body">
              We sent a 6-digit code to your <span className="font-semibold">@{pending.domain}</span> inbox. It expires in a few minutes.
            </p>
            {pending.dev_otp_preview && (
              <Alert tone="info">
                Dev mode: code is <span className="font-mono font-semibold">{pending.dev_otp_preview}</span>
              </Alert>
            )}
            <form onSubmit={confirm} className="flex flex-col gap-3">
              <Field label="Verification code">
                <Input
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  pattern="\d{6}"
                  maxLength={6}
                  required
                  value={otp}
                  onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
                  className="font-mono text-[20px] tracking-[0.4em] text-center"
                />
              </Field>
              {error && <Alert>{error}</Alert>}
              <Button type="submit" disabled={busy || otp.length !== 6} className="h-11">
                {busy ? "Verifying…" : "Verify"}
              </Button>
              <Button variant="ghost" onClick={() => { setPending(null); setOtp(""); setError(null); }}>
                Use a different email
              </Button>
            </form>
          </Card>
        )
      ) : (
        <form onSubmit={initiate} className="flex flex-col gap-4">
          <Card as="section">
            <Field label="Company">
              <Select required value={slug} onChange={(e) => { setSlug(e.target.value); setNeedEvidence(false); }}>
                <option value="" disabled>Select your company</option>
                {companies.data?.map((c) => <option key={c.id} value={c.slug}>{c.name}</option>)}
              </Select>
            </Field>
            {company && company.relationship_type !== "INDEPENDENT" && company.relationship_note && (
              <Alert tone="info">{company.relationship_note}</Alert>
            )}
            <Field label="Official work email" hint="Used once to send a code. We store only a one-way hash.">
              <Input type="email" required autoComplete="off" value={email} onChange={(e) => setEmail(e.target.value)} placeholder={`you@${company?.website.replace(/^https?:\/\/(www\.)?/, "").split("/")[0] || "company.com"}`} />
            </Field>
            <Field label="Employment status">
              <Select value={status} onChange={(e) => setStatus(e.target.value as EmploymentStatus)}>
                <option value="CURRENT">I currently work here</option>
                <option value="FORMER">I used to work here</option>
              </Select>
            </Field>
            {showEvidence && (
              <Field
                label="Evidence for manual review"
                hint="Team, joining/leaving year, or a reference to an offer/relieving letter. Don't paste personal documents."
              >
                <Textarea rows={3} required maxLength={800} value={evidence} onChange={(e) => setEvidence(e.target.value)} />
              </Field>
            )}
          </Card>
          <Alert tone="info">
            Email verification proves inbox access, not every claim. Shared, acquired or unlisted domains and former-employee claims are
            reviewed manually, and badges expire periodically.
          </Alert>
          {error && <Alert>{error}</Alert>}
          <Button type="submit" disabled={busy || !slug} className="h-11">
            <Icon name="mail" className="text-[18px]" /> {busy ? "Sending…" : "Send verification"}
          </Button>
        </form>
      )}
    </>
  );
}
