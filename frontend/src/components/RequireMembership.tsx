"use client";

import Link from "next/link";
import { api, type ViewerContext } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Alert, ButtonLink, Icon, Skeleton, useLoad, VerifiedBadge } from "./ui";

/** Gate a contribution form behind a company-scoped permission. */
export function RequireMembership({
  slug,
  permission,
  children,
}: {
  slug: string;
  permission: string;
  children: React.ReactNode;
}) {
  const { user, loading } = useAuth();
  const viewer = useLoad(() => api<ViewerContext>(`/api/companies/${slug}/viewer`), [slug, user?.id]);

  if (loading || viewer.loading) return <Skeleton rows={2} />;
  if (!user) {
    return (
      <Alert tone="info">
        <Link href={`/login?next=/companies/${slug}`} className="font-semibold underline">Sign in</Link> to contribute.
      </Alert>
    );
  }
  if (viewer.error) return <Alert>{viewer.error}</Alert>;
  const v = viewer.data!;
  if (!v.permissions.includes(permission)) {
    const m = v.membership;
    const reason =
      m?.status === "VERIFIED" && permission === "referral.publish"
        ? "Only current verified employees can publish referrals."
        : m?.status === "REVOKED"
          ? "Your verification for this company was revoked. You can appeal from your profile."
          : m?.status === "EXPIRED"
            ? "Your verification has expired. Re-verify your official email to continue."
            : m?.status === "PENDING"
              ? "Your verification is still pending."
              : "You need a verified membership for this company to contribute here. Other company badges don't carry over.";
    return (
      <div className="flex flex-col gap-3">
        <Alert tone="warning">{reason}</Alert>
        {m?.status !== "REVOKED" && m?.status !== "PENDING" && !(m?.status === "VERIFIED") && (
          <ButtonLink href={`/verify?company=${slug}`} variant="secondary">
            <Icon name="verified_user" /> Verify company email
          </ButtonLink>
        )}
      </div>
    );
  }
  return (
    <>
      <div className="flex items-center gap-2 text-body-sm text-on-surface-variant">
        Contributing as <VerifiedBadge label={v.membership!.badge_label} former={v.membership!.employment_status === "FORMER"} />
      </div>
      {children}
    </>
  );
}
