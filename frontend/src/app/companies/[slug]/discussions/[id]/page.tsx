"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { DiscussionCard } from "@/components/cards";
import { Alert, Button, Card, errText, Icon, Skeleton, Textarea, useLoad, VerifiedBadge } from "@/components/ui";
import { api, timeAgo, type Comment, type Discussion, type ViewerContext } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function DiscussionThread() {
  const { slug, id } = useParams<{ slug: string; id: string }>();
  const { user } = useAuth();
  const thread = useLoad(() => api<Discussion>(`/api/companies/${slug}/discussions/${id}`), [slug, id, user?.id]);
  const viewer = useLoad(() => api<ViewerContext>(`/api/companies/${slug}/viewer`), [slug, user?.id]);
  const [body, setBody] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const canComment = viewer.data?.permissions.includes("discussion.comment");

  if (thread.error) return <Alert>{thread.error}</Alert>;
  if (!thread.data) return <Skeleton rows={2} />;
  const d = thread.data;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const c = await api<Comment>(`/api/companies/${slug}/discussions/${id}/comments`, { method: "POST", json: { body } });
      thread.setData({ ...d, comments: [...d.comments, c], comment_count: d.comment_count + 1 });
      setBody("");
    } catch (err) {
      setError(errText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <Link href={`/companies/${slug}?tab=discussions`} className="text-label font-semibold text-on-surface-variant inline-flex items-center gap-1">
        <Icon name="arrow_back" className="text-[18px]" /> {d.company_name || "Community"}
      </Link>
      <DiscussionCard d={{ ...d, body: d.body }} onChange={(nd) => thread.setData({ ...nd, comments: d.comments })} />
      <section aria-label="Comments" className="flex flex-col gap-2">
        <h2 className="font-headline text-title-sm font-semibold">{d.comment_count} comment{d.comment_count === 1 ? "" : "s"}</h2>
        {d.comments.map((c) => (
          <Card key={c.id} className="!gap-1.5">
            <p className="text-label font-semibold">
              {c.contributor_alias} <span className="font-normal text-on-surface-variant">· {timeAgo(c.created_at)}</span>
            </p>
            <VerifiedBadge label={c.badge_label} former={c.employment_status === "FORMER"} />
            <p className="text-body whitespace-pre-line">{c.body}</p>
          </Card>
        ))}
        {canComment ? (
          <form onSubmit={submit} className="flex flex-col gap-2">
            <Textarea rows={3} required minLength={2} maxLength={1500} placeholder="Add a comment" value={body} onChange={(e) => setBody(e.target.value)} aria-label="Comment" />
            {error && <Alert>{error}</Alert>}
            <Button type="submit" disabled={busy || body.trim().length < 2} className="self-end">
              {busy ? "Posting…" : "Comment"}
            </Button>
          </form>
        ) : (
          <p className="text-body-sm text-on-surface-variant">
            Only verified members of this company can comment and vote.{" "}
            {user ? <Link href={`/verify?company=${slug}`} className="underline">Verify</Link> : <Link href="/login" className="underline">Sign in</Link>}
          </p>
        )}
      </section>
    </>
  );
}
