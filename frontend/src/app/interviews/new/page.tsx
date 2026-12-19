"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { Skeleton } from "@/components/ui";
import { useAuth } from "@/lib/auth";

/** Entry point from the Interviews page: route to the user's verified company form. */
export default function ShareInterviewRedirect() {
  const { user, loading } = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (loading) return;
    if (!user) return router.replace("/login?next=/interviews/new");
    const m = user.memberships.find((x) => x.status === "VERIFIED");
    router.replace(m ? `/companies/${m.company_slug}/interviews/new` : "/verify");
  }, [user, loading, router]);
  return <Skeleton rows={2} />;
}
