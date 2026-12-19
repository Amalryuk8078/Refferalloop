"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Alert, Avatar, Badge, Button, ButtonLink, Card, Empty, errText, Icon, Skeleton, Stat, Textarea, useLoad, VerifiedBadge } from "@/components/ui";
import { api, initials, timeAgo, type Appeal, type Membership, type VerificationHistoryItem } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const STATUS_TONE = { VERIFIED: "success", PENDING: "warning", EXPIRED: "warning", REVOKED: "error" } as const;

export default function ProfilePage() {
  const { user, loading, logout } = useAuth();
  const router = useRouter();
  const history = useLoad(() => (user ? api<VerificationHistoryItem[]>("/api/verifications/history") : Promise.resolve([])), [user?.id]);
  const appeals = useLoad(() => (user ? api<Appeal[]>("/api/appeals/mine") : Promise.resolve([])), [user?.id]);

  useEffect(() => {
    if (!loading && !user) router.replace("/login?next=/profile");
  }, [loading, user, router]);
  if (!user) return <Skeleton />;

  const verified = user.memberships.filter((m) => m.status === "VERIFIED");

  return (
    <>
      <Card as="section">
        <div className="flex items-center gap-3">
          <Avatar text={initials(user.public_alias)} tone="secondary" />
          <div className="min-w-0 flex-1">
            <p className="font-headline text-title font-semibold truncate">{user.public_alias}</p>
            <p className="text-body-sm text-on-surface-variant">Public community handle</p>
          </div>
          {verified.length > 0 && <Badge tone="secondary">Verified</Badge>}
        </div>
        <div className="grid grid-cols-3 gap-2 p-2 rounded bg-surface-low">
          <Stat label="Companies" value={verified.length} accent />
          <Stat label="Role" value={user.role.toLowerCase()} />
          <Stat label="Joined" value={new Date(user.created_at).toLocaleDateString(undefined, { month: "short", year: "numeric" })} />
        </div>
        <p className="text-body-sm text-on-surface-variant flex items-center gap-1">
          <Icon name="lock" className="text-[16px]" /> Account email {user.account_email_masked} — private, visible only to you
        </p>
      </Card>

      <section className="flex flex-col gap-2">
        <div className="flex items-center justify-between">
          <h2 className="font-headline text-title font-semibold">Company verifications</h2>
          <ButtonLink href="/verify" variant="outline" className="h-9">
            <Icon name="add" className="text-[18px]" /> Add company
          </ButtonLink>
        </div>
        {user.memberships.length === 0 ? (
          <Empty icon="verified_user" title="No verified companies yet">
            Verify your official work email to join your company's community and contribute.
          </Empty>
        ) : (
          user.memberships.map((m) => <MembershipRow key={m.id} m={m} hasPendingAppeal={!!appeals.data?.some((a) => a.target_id === m.id && a.status === "PENDING")} onAppealed={appeals.reload} />)
        )}
      </section>

      {appeals.data && appeals.data.length > 0 && (
        <Card as="section">
          <h2 className="font-headline text-title-sm font-semibold">Appeals</h2>
          <ul className="flex flex-col gap-2">
            {appeals.data.map((a) => (
              <li key={a.id} className="flex items-start justify-between gap-2 text-body">
                <span className="min-w-0">
                  {a.appeal_type === "VERIFICATION_REVOCATION" ? "Verification revocation" : "Content moderation"}
                  <span className="block text-body-sm text-on-surface-variant">{a.moderator_note ?? a.reason}</span>
                </span>
                <Badge tone={a.status === "APPROVED" ? "success" : a.status === "REJECTED" ? "error" : "warning"}>{a.status}</Badge>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <Card as="section">
        <h2 className="font-headline text-title-sm font-semibold">Verification history</h2>
        {history.data?.length === 0 && <p className="text-body text-on-surface-variant">No events yet.</p>}
        <ol className="flex flex-col gap-2">
          {history.data?.slice(0, 20).map((h) => (
            <li key={h.id} className="flex gap-2 text-body">
              <Icon name="history" className="text-[18px] text-outline mt-0.5" />
              <span className="min-w-0">
                <span className="font-semibold">{h.company_name}</span> · {h.event_type.replaceAll("_", " ").toLowerCase()}
                <span className="block text-body-sm text-on-surface-variant">{h.detail} · {timeAgo(h.created_at)}</span>
              </span>
            </li>
          ))}
        </ol>
      </Card>

      <Card as="section" className="!gap-0 !p-0 overflow-hidden">
        {(user.role === "MODERATOR" || user.role === "ADMIN") && <SettingsLink href="/moderation" icon="shield" label="Moderation queue" />}
        <SettingsLink href="/verify" icon="verified_user" label="Employee verification" />
        <button type="button" onClick={() => { logout(); router.push("/"); }} className="w-full flex items-center gap-3 px-4 h-12 text-left hover:bg-surface-low text-error">
          <Icon name="logout" /> Sign out
        </button>
      </Card>
    </>
  );
}

function SettingsLink({ href, icon, label }: { href: string; icon: string; label: string }) {
  return (
    <Link href={href} className="flex items-center gap-3 px-4 h-12 hover:bg-surface-low border-b border-outline-variant">
      <Icon name={icon} className="text-on-surface-variant" />
      <span className="flex-1 text-body font-semibold">{label}</span>
      <Icon name="chevron_right" className="text-outline" />
    </Link>
  );
}

function MembershipRow({ m, hasPendingAppeal, onAppealed }: { m: Membership; hasPendingAppeal: boolean; onAppealed: () => void }) {
  const [appealing, setAppealing] = useState(false);
  const [reason, setReason] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const expSoon = m.expires_at && new Date(m.expires_at).getTime() - Date.now() < 14 * 86400000;

  const appeal = async () => {
    try {
      await api("/api/appeals", { method: "POST", json: { appeal_type: "VERIFICATION_REVOCATION", target_id: m.id, reason } });
      setMsg({ ok: true, text: "Appeal submitted. A moderator will review it." });
      setAppealing(false);
      onAppealed();
    } catch (e) {
      setMsg({ ok: false, text: errText(e) });
    }
  };

  return (
    <Card>
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <Link href={`/companies/${m.company_slug}`} className="font-headline text-title-sm font-semibold hover:underline">{m.company_name}</Link>
          <div><VerifiedBadge label={m.badge_label} former={m.employment_status === "FORMER"} /></div>
          <p className="text-body-sm text-on-surface-variant">
            via {m.verification_method === "MANUAL" ? "manual review" : "email code"}
            {m.expires_at && m.status === "VERIFIED" && ` · expires ${new Date(m.expires_at).toLocaleDateString()}`}
          </p>
        </div>
        <Badge tone={STATUS_TONE[m.status]}>{m.status}</Badge>
      </div>
      {m.status === "REVOKED" && m.revoked_reason && <Alert tone="error">Revoked: {m.revoked_reason}</Alert>}
      {msg && <Alert tone={msg.ok ? "success" : "error"}>{msg.text}</Alert>}
      <div className="flex gap-2 flex-wrap">
        {(m.status === "EXPIRED" || (m.status === "VERIFIED" && expSoon)) && (
          <ButtonLink href={`/verify?company=${m.company_slug}`} variant="secondary" className="h-9">Re-verify</ButtonLink>
        )}
        {m.status === "REVOKED" && !hasPendingAppeal && !appealing && (
          <Button variant="outline" className="h-9" onClick={() => setAppealing(true)}>Appeal revocation</Button>
        )}
        {hasPendingAppeal && <Badge tone="warning">Appeal pending</Badge>}
      </div>
      {appealing && (
        <div className="flex flex-col gap-2">
          <Textarea rows={3} minLength={10} maxLength={1500} placeholder="Explain why the revocation should be reconsidered" value={reason} onChange={(e) => setReason(e.target.value)} />
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setAppealing(false)}>Cancel</Button>
            <Button onClick={appeal} disabled={reason.trim().length < 10}>Submit appeal</Button>
          </div>
        </div>
      )}
    </Card>
  );
}
