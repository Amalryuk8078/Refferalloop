"use client";

import Link from "next/link";
import { useState } from "react";
import { Alert, Badge, Button, Card, Chip, ChipRow, Empty, errText, Input, PageHeader, Skeleton, useLoad, VerifiedBadge } from "@/components/ui";
import {
  api,
  timeAgo,
  type AdminMembership,
  type Appeal,
  type AuditLog,
  type ModerationSummary,
  type PositionRevision,
  type ReportItem,
  type VerificationRequestItem,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";

type Q = "verifications" | "positions" | "reports" | "appeals" | "members" | "audit";

export default function ModerationPage() {
  const { user, loading } = useAuth();
  const [q, setQ] = useState<Q>("verifications");
  const summary = useLoad(() => (user ? api<ModerationSummary>("/api/moderation/summary") : Promise.resolve(null)), [user?.id, q]);

  if (loading) return <Skeleton />;
  if (!user || (user.role !== "MODERATOR" && user.role !== "ADMIN")) {
    return <Alert>Moderator access required. <Link className="underline" href="/login?next=/moderation">Sign in</Link></Alert>;
  }
  const s = summary.data;
  const tabs: [Q, string, number | undefined][] = [
    ["verifications", "Verifications", s?.pending_verifications],
    ["positions", "Positions", s?.pending_revisions],
    ["reports", "Reports", s?.open_reports],
    ["appeals", "Appeals", s?.pending_appeals],
    ["members", "Memberships", undefined],
    ["audit", "Audit log", undefined],
  ];

  return (
    <>
      <PageHeader title="Moderation" subtitle="Every decision is recorded in the audit trail" />
      <ChipRow label="Queues">
        {tabs.map(([k, label, n]) => (
          <Chip key={k} active={q === k} onClick={() => setQ(k)}>
            {label}
            {n ? <span className="ml-1 font-mono">{n}</span> : null}
          </Chip>
        ))}
      </ChipRow>
      {q === "verifications" && <Verifications onDone={summary.reload} />}
      {q === "positions" && <Revisions onDone={summary.reload} />}
      {q === "reports" && <Reports onDone={summary.reload} />}
      {q === "appeals" && <Appeals onDone={summary.reload} />}
      {q === "members" && <Members />}
      {q === "audit" && <Audit />}
    </>
  );
}

function useDecide(onDone: () => void, reload: () => void) {
  const [error, setError] = useState<string | null>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const decide = async (path: string, decision: string, id: string) => {
    setError(null);
    try {
      await api(path, { method: "POST", json: { decision, note: notes[id] ?? "" } });
      reload();
      onDone();
    } catch (e) {
      setError(errText(e));
    }
  };
  const noteInput = (id: string) => (
    <Input placeholder="Note (optional, shared with user)" value={notes[id] ?? ""} onChange={(e) => setNotes({ ...notes, [id]: e.target.value })} />
  );
  return { error, decide, noteInput };
}

function Verifications({ onDone }: { onDone: () => void }) {
  const list = useLoad(() => api<VerificationRequestItem[]>("/api/moderation/verification-requests"), []);
  const { error, decide, noteInput } = useDecide(onDone, list.reload);
  if (!list.data) return <Skeleton />;
  return (
    <>
      {error && <Alert>{error}</Alert>}
      {list.data.length === 0 && <Empty icon="task_alt" title="No pending manual verifications" />}
      {list.data.map((r) => (
        <Card key={r.id}>
          <div className="flex justify-between gap-2">
            <div>
              <p className="font-headline text-title-sm font-semibold">{r.company_name}</p>
              <p className="text-body-sm text-on-surface-variant">
                {r.user_alias} · {r.work_email_masked} · claims {r.employment_status.toLowerCase()} · {timeAgo(r.created_at)}
              </p>
            </div>
            {r.ambiguity_flag && <Badge tone="warning">Ambiguous</Badge>}
          </div>
          {r.ambiguity_reason && <Alert tone="warning">{r.ambiguity_reason}</Alert>}
          <p className="text-body"><span className="font-semibold">Evidence: </span>{r.evidence_note ?? "—"}</p>
          {noteInput(r.id)}
          <div className="flex gap-2 justify-end">
            <Button variant="danger" onClick={() => decide(`/api/moderation/verification-requests/${r.id}/decision`, "REJECT", r.id)}>Reject</Button>
            <Button onClick={() => decide(`/api/moderation/verification-requests/${r.id}/decision`, "APPROVE", r.id)}>Approve badge</Button>
          </div>
        </Card>
      ))}
    </>
  );
}

function Revisions({ onDone }: { onDone: () => void }) {
  const list = useLoad(() => api<PositionRevision[]>("/api/moderation/position-revisions"), []);
  const { error, decide, noteInput } = useDecide(onDone, list.reload);
  if (!list.data) return <Skeleton />;
  return (
    <>
      {error && <Alert>{error}</Alert>}
      {list.data.length === 0 && <Empty icon="task_alt" title="No pending position changes" />}
      {list.data.map((r) => (
        <Card key={r.id}>
          <div className="flex justify-between gap-2">
            <div>
              <p className="font-headline text-title-sm font-semibold">{String(r.proposed_data.title)}</p>
              <p className="text-body-sm text-on-surface-variant">{r.company_name} · {timeAgo(r.created_at)}</p>
              <VerifiedBadge label={r.badge_label} />
            </div>
            <Badge tone={r.change_type === "CREATE" ? "success" : "secondary"}>{r.change_type}</Badge>
          </div>
          <p className="text-body"><span className="font-semibold">Summary: </span>{r.change_summary}</p>
          <details className="text-body-sm">
            <summary className="cursor-pointer text-on-surface-variant">Proposed fields</summary>
            <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 mt-2">
              {Object.entries(r.proposed_data).map(([k, v]) => (
                <div key={k} className="contents">
                  <dt className="font-mono text-on-surface-variant">{k}</dt>
                  <dd className="whitespace-pre-line">{Array.isArray(v) ? v.join(", ") : String(v)}</dd>
                </div>
              ))}
            </dl>
          </details>
          {noteInput(r.id)}
          <div className="flex gap-2 justify-end">
            <Button variant="danger" onClick={() => decide(`/api/moderation/position-revisions/${r.id}/decision`, "REJECT", r.id)}>Reject</Button>
            <Button onClick={() => decide(`/api/moderation/position-revisions/${r.id}/decision`, "APPROVE", r.id)}>Approve & publish</Button>
          </div>
        </Card>
      ))}
    </>
  );
}

function Reports({ onDone }: { onDone: () => void }) {
  const list = useLoad(() => api<ReportItem[]>("/api/moderation/reports"), []);
  const { error, decide, noteInput } = useDecide(onDone, list.reload);
  if (!list.data) return <Skeleton />;
  return (
    <>
      {error && <Alert>{error}</Alert>}
      {list.data.length === 0 && <Empty icon="task_alt" title="No open reports" />}
      {list.data.map((r) => (
        <Card key={r.id}>
          <div className="flex justify-between gap-2">
            <p className="font-headline text-title-sm font-semibold">{r.reason.replaceAll("_", " ")}</p>
            <Badge>{r.target_type}</Badge>
          </div>
          <p className="text-body-sm text-on-surface-variant font-mono">Target {r.target_id} · {timeAgo(r.created_at)}</p>
          {r.details && <p className="text-body">{r.details}</p>}
          {noteInput(r.id)}
          <div className="flex gap-2 justify-end">
            <Button variant="outline" onClick={() => decide(`/api/moderation/reports/${r.id}/decision`, "DISMISS", r.id)}>Dismiss</Button>
            <Button variant="danger" onClick={() => decide(`/api/moderation/reports/${r.id}/decision`, "RESOLVE", r.id)}>Remove content</Button>
          </div>
        </Card>
      ))}
    </>
  );
}

function Appeals({ onDone }: { onDone: () => void }) {
  const list = useLoad(() => api<Appeal[]>("/api/moderation/appeals"), []);
  const { error, decide, noteInput } = useDecide(onDone, list.reload);
  if (!list.data) return <Skeleton />;
  return (
    <>
      {error && <Alert>{error}</Alert>}
      {list.data.length === 0 && <Empty icon="task_alt" title="No pending appeals" />}
      {list.data.map((a) => (
        <Card key={a.id}>
          <div className="flex justify-between gap-2">
            <p className="font-headline text-title-sm font-semibold">{a.user_alias}</p>
            <Badge>{a.appeal_type.replaceAll("_", " ")}</Badge>
          </div>
          <p className="text-body">{a.reason}</p>
          {noteInput(a.id)}
          <div className="flex gap-2 justify-end">
            <Button variant="danger" onClick={() => decide(`/api/moderation/appeals/${a.id}/decision`, "REJECT", a.id)}>Reject</Button>
            <Button onClick={() => decide(`/api/moderation/appeals/${a.id}/decision`, "APPROVE", a.id)}>Approve & restore</Button>
          </div>
        </Card>
      ))}
    </>
  );
}

function Members() {
  const list = useLoad(() => api<AdminMembership[]>("/api/moderation/memberships"), []);
  const [revoking, setRevoking] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const revoke = async (id: string) => {
    setError(null);
    try {
      await api(`/api/moderation/memberships/${id}/revoke`, { method: "POST", json: { reason } });
      setRevoking(null);
      setReason("");
      list.reload();
    } catch (e) {
      setError(errText(e));
    }
  };
  if (!list.data) return <Skeleton />;
  return (
    <>
      {error && <Alert>{error}</Alert>}
      {list.data.map((m) => (
        <Card key={m.id} className="!gap-2">
          <div className="flex justify-between gap-2">
            <div className="min-w-0">
              <p className="text-label font-semibold">{m.user_alias} · {m.company_name}</p>
              <VerifiedBadge label={m.badge_label} former={m.employment_status === "FORMER"} />
            </div>
            <Badge tone={m.status === "VERIFIED" ? "success" : m.status === "REVOKED" ? "error" : "warning"}>{m.status}</Badge>
          </div>
          {m.status !== "REVOKED" && (revoking === m.id ? (
            <div className="flex gap-2">
              <Input placeholder="Reason (shown to user)" value={reason} onChange={(e) => setReason(e.target.value)} />
              <Button variant="danger" disabled={reason.trim().length < 5} onClick={() => revoke(m.id)}>Revoke</Button>
            </div>
          ) : (
            <Button variant="ghost" className="self-end h-8" onClick={() => { setRevoking(m.id); setReason(""); }}>Revoke verification</Button>
          ))}
        </Card>
      ))}
    </>
  );
}

function Audit() {
  const list = useLoad(() => api<AuditLog[]>("/api/moderation/audit-logs?limit=200"), []);
  if (!list.data) return <Skeleton />;
  return (
    <Card as="section" className="!gap-0 !p-0">
      <ol className="divide-y divide-outline-variant">
        {list.data.map((a) => (
          <li key={a.id} className="px-4 py-2.5 text-body flex justify-between gap-3">
            <span className="min-w-0">
              <span className="font-mono text-[12px] font-medium">{a.action}</span>
              <span className="block text-body-sm text-on-surface-variant truncate">
                {a.actor_alias ?? "system"} → {a.target_type.toLowerCase()} {a.target_id.slice(0, 8)}
              </span>
            </span>
            <span className="text-body-sm text-on-surface-variant whitespace-nowrap">{timeAgo(a.created_at)}</span>
          </li>
        ))}
      </ol>
    </Card>
  );
}
