"""Company discussions, interview experiences/questions, salary insights, comments & votes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit import log_audit
from app.database import get_db
from app.deps import (
    check_and_record_rate_limit,
    ensure_utc,
    get_company_by_slug,
    get_current_user,
    get_optional_user,
)
from app.models import (
    Company,
    CompanyMembership,
    Discussion,
    DiscussionComment,
    DiscussionVote,
    Position,
    User,
)
from app.permissions import CompanyPermission, require_company_permission
from app.schemas import (
    CommentCreateRequest,
    DiscussionCommentOut,
    DiscussionCreateRequest,
    DiscussionOut,
    VoteRequest,
)
from app.security import content_fingerprint
from app.services import ensure_not_duplicate, get_company_position

router = APIRouter(prefix="/api/companies/{slug}/discussions", tags=["Discussions"])


def _serialize_comment(db: Session, c: DiscussionComment) -> DiscussionCommentOut:
    m = db.get(CompanyMembership, c.membership_id)
    author = db.get(User, c.user_id)
    return DiscussionCommentOut(
        id=c.id,
        contributor_alias=author.public_alias if author else "Contributor",
        badge_label=m.badge_label if m else "Verified Employee",
        employment_status=m.employment_status if m else "CURRENT",
        body=c.body,
        created_at=ensure_utc(c.created_at),
    )


def serialize_discussion(
    db: Session, company: Company, d: Discussion, viewer: User | None, with_comments: bool = False
) -> DiscussionOut:
    m = db.get(CompanyMembership, d.membership_id)
    author = db.get(User, d.user_id)
    position = db.get(Position, d.position_id) if d.position_id else None
    user_vote = 0
    if viewer:
        v = db.scalar(
            select(DiscussionVote).where(
                DiscussionVote.discussion_id == d.id, DiscussionVote.user_id == viewer.id
            )
        )
        user_vote = v.value if v else 0
    comment_count = db.scalar(
        select(func.count(DiscussionComment.id)).where(
            DiscussionComment.discussion_id == d.id, DiscussionComment.status == "PUBLISHED"
        )
    ) or 0
    comments = []
    if with_comments:
        rows = db.scalars(
            select(DiscussionComment)
            .where(DiscussionComment.discussion_id == d.id, DiscussionComment.status == "PUBLISHED")
            .order_by(DiscussionComment.created_at.asc())
        ).all()
        comments = [_serialize_comment(db, c) for c in rows]
    return DiscussionOut(
        id=d.id,
        company_id=company.id,
        company_slug=company.slug,
        company_name=company.name,
        position_id=d.position_id,
        position_title=position.title if position else None,
        category=d.category,
        title=d.title,
        body=d.body,
        salary_amount_text=d.salary_amount_text,
        interview_outcome=d.interview_outcome,
        contributor_alias=author.public_alias if author else "Contributor",
        badge_label=m.badge_label if m else "Verified Employee",
        employment_status=m.employment_status if m else "CURRENT",
        score=d.score,
        user_vote=user_vote,
        comment_count=comment_count,
        comments=comments,
        status=d.status,
        created_at=ensure_utc(d.created_at),
    )


def _get_discussion(db: Session, company: Company, discussion_id: str) -> Discussion:
    d = db.get(Discussion, discussion_id)
    if not d or d.company_id != company.id or d.status != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Discussion not found.")
    return d


@router.get("", response_model=list[DiscussionOut])
def list_discussions(
    slug: str,
    category: str | None = None,
    position_id: str | None = None,
    sort: str = "new",
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    company = get_company_by_slug(db, slug)
    stmt = select(Discussion).where(Discussion.company_id == company.id, Discussion.status == "PUBLISHED")
    if category:
        stmt = stmt.where(Discussion.category == category.upper())
    if position_id:
        stmt = stmt.where(Discussion.position_id == position_id)
    if sort == "top":
        stmt = stmt.order_by(Discussion.score.desc(), Discussion.created_at.desc())
    else:
        stmt = stmt.order_by(Discussion.created_at.desc())
    return [serialize_discussion(db, company, d, viewer) for d in db.scalars(stmt.limit(100)).all()]


@router.get("/{discussion_id}", response_model=DiscussionOut)
def get_discussion(
    slug: str,
    discussion_id: str,
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    company = get_company_by_slug(db, slug)
    return serialize_discussion(db, company, _get_discussion(db, company, discussion_id), viewer, True)


@router.post("", response_model=DiscussionOut, status_code=status.HTTP_201_CREATED)
def create_discussion(
    slug: str,
    payload: DiscussionCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    company = get_company_by_slug(db, slug)
    membership = require_company_permission(db, user, company, CompanyPermission.POST_DISCUSSION)
    get_company_position(db, company, payload.position_id)

    if payload.category == "SALARY_INSIGHT" and not (payload.salary_amount_text or "").strip():
        raise HTTPException(status_code=422, detail="Salary insights must include a salary figure or range.")

    check_and_record_rate_limit(
        db,
        bucket_key=f"discussion_create:{user.id}",
        limit=10,
        window_seconds=3600,
        error_message="You're posting too quickly. Please wait before creating another post.",
    )
    fingerprint = content_fingerprint(company.id, payload.title, payload.body)
    ensure_not_duplicate(db, Discussion, company.id, fingerprint, {"HIDDEN"})

    d = Discussion(
        company_id=company.id,
        position_id=payload.position_id,
        user_id=user.id,
        membership_id=membership.id,
        verification_request_id=membership.active_verification_request_id,
        category=payload.category,
        title=payload.title.strip(),
        body=payload.body.strip(),
        salary_amount_text=(payload.salary_amount_text or "").strip() or None,
        interview_outcome=(payload.interview_outcome or "").strip() or None,
        content_hash=fingerprint,
        status="PUBLISHED",
    )
    db.add(d)
    db.flush()
    log_audit(db, "DISCUSSION_POSTED", "DISCUSSION", d.id, actor_id=user.id,
              metadata={"company_slug": company.slug, "category": payload.category})
    db.commit()
    return serialize_discussion(db, company, d, user)


@router.post("/{discussion_id}/comments", response_model=DiscussionCommentOut, status_code=status.HTTP_201_CREATED)
def add_comment(
    slug: str,
    discussion_id: str,
    payload: CommentCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    company = get_company_by_slug(db, slug)
    membership = require_company_permission(db, user, company, CompanyPermission.COMMENT)
    d = _get_discussion(db, company, discussion_id)
    check_and_record_rate_limit(
        db,
        bucket_key=f"comment_create:{user.id}",
        limit=30,
        window_seconds=3600,
        error_message="You're commenting too quickly. Please slow down.",
    )
    body = payload.body.strip()
    dup = db.scalar(
        select(DiscussionComment.id).where(
            DiscussionComment.discussion_id == d.id,
            DiscussionComment.user_id == user.id,
            DiscussionComment.body == body,
        )
    )
    if dup:
        raise HTTPException(status_code=409, detail="You already posted this comment.")
    c = DiscussionComment(discussion_id=d.id, user_id=user.id, membership_id=membership.id, body=body)
    db.add(c)
    db.commit()
    return _serialize_comment(db, c)


@router.post("/{discussion_id}/vote", response_model=DiscussionOut)
def vote(
    slug: str,
    discussion_id: str,
    payload: VoteRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Toggle-style voting: same value again removes the vote."""
    company = get_company_by_slug(db, slug)
    require_company_permission(db, user, company, CompanyPermission.VOTE)
    d = _get_discussion(db, company, discussion_id)
    existing = db.scalar(
        select(DiscussionVote).where(DiscussionVote.discussion_id == d.id, DiscussionVote.user_id == user.id)
    )
    if existing and existing.value == payload.value:
        db.delete(existing)
    elif existing:
        existing.value = payload.value
    else:
        db.add(DiscussionVote(discussion_id=d.id, user_id=user.id, value=payload.value))
    db.flush()
    d.score = db.scalar(
        select(func.coalesce(func.sum(DiscussionVote.value), 0)).where(DiscussionVote.discussion_id == d.id)
    ) or 0
    db.commit()
    return serialize_discussion(db, company, d, user)
