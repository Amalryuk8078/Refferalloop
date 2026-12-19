"""Structured interview experiences (rounds, difficulty, outcome, topics, questions)."""

from __future__ import annotations

import json
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.audit import log_audit
from app.database import get_db
from app.deps import check_and_record_rate_limit, ensure_utc, get_company_by_slug, get_current_user
from app.models import Company, CompanyMembership, InterviewExperience, User
from app.permissions import CompanyPermission, require_company_permission
from app.schemas import InterviewCreateRequest, InterviewOut
from app.security import content_fingerprint
from app.services import ensure_not_duplicate, get_company_position

router = APIRouter(prefix="/api", tags=["Interviews"])


def serialize_interview(db: Session, i: InterviewExperience) -> InterviewOut:
    company = db.get(Company, i.company_id)
    m = db.get(CompanyMembership, i.membership_id)
    author = db.get(User, i.user_id)
    return InterviewOut(
        id=i.id,
        company_id=i.company_id,
        company_slug=company.slug if company else "",
        company_name=company.name if company else "",
        company_monogram=company.logo_monogram if company else "",
        company_color=company.brand_color if company else "#4338CA",
        position_id=i.position_id,
        position_title=i.position_title,
        experience_level=i.experience_level,
        interview_period=i.interview_period,
        rounds_count=i.rounds_count,
        difficulty=i.difficulty,
        outcome=i.outcome,
        topics=json.loads(i.topics or "[]"),
        questions_asked=json.loads(i.questions_asked or "[]"),
        technical_summary=i.technical_summary,
        hr_experience=i.hr_experience,
        contributor_alias=author.public_alias if author else "Contributor",
        badge_label=m.badge_label if m else "Verified Employee",
        employment_status=m.employment_status if m else "CURRENT",
        status=i.status,
        created_at=ensure_utc(i.created_at),
    )


def _query(
    db: Session,
    company: Company | None,
    q: str | None,
    difficulty: str | None,
    topic: str | None,
    position_id: str | None,
):
    stmt = (
        select(InterviewExperience)
        .join(Company, Company.id == InterviewExperience.company_id)
        .where(InterviewExperience.status == "PUBLISHED", Company.is_active.is_(True))
        .order_by(InterviewExperience.created_at.desc())
    )
    if company is not None:
        stmt = stmt.where(InterviewExperience.company_id == company.id)
    if difficulty:
        stmt = stmt.where(InterviewExperience.difficulty == difficulty.upper())
    if position_id:
        stmt = stmt.where(InterviewExperience.position_id == position_id)
    if q and q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(InterviewExperience.position_title.ilike(like), Company.name.ilike(like)))
    rows = list(db.scalars(stmt.limit(200)).all())
    if topic:
        t = topic.strip().lower()
        rows = [r for r in rows if t in (x.lower() for x in json.loads(r.topics or "[]"))]
    return [serialize_interview(db, r) for r in rows]


@router.get("/interviews", response_model=list[InterviewOut])
def list_all_interviews(
    q: str | None = None,
    company: str | None = Query(default=None, description="Company slug"),
    difficulty: str | None = None,
    topic: str | None = None,
    db: Session = Depends(get_db),
):
    co = get_company_by_slug(db, company) if company else None
    return _query(db, co, q, difficulty, topic, None)


@router.get("/interviews/topics", response_model=list[str])
def popular_topics(limit: int = 15, db: Session = Depends(get_db)):
    counter: Counter[str] = Counter()
    for raw in db.scalars(select(InterviewExperience.topics).where(InterviewExperience.status == "PUBLISHED")).all():
        counter.update(json.loads(raw or "[]"))
    return [t for t, _ in counter.most_common(min(limit, 50))]


@router.get("/companies/{slug}/interviews", response_model=list[InterviewOut])
def list_company_interviews(
    slug: str,
    q: str | None = None,
    difficulty: str | None = None,
    topic: str | None = None,
    position_id: str | None = None,
    db: Session = Depends(get_db),
):
    return _query(db, get_company_by_slug(db, slug), q, difficulty, topic, position_id)


@router.post("/companies/{slug}/interviews", response_model=InterviewOut, status_code=status.HTTP_201_CREATED)
def share_interview(
    slug: str,
    payload: InterviewCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    company = get_company_by_slug(db, slug)
    membership = require_company_permission(db, user, company, CompanyPermission.SHARE_INTERVIEW)
    position = get_company_position(db, company, payload.position_id)
    if not payload.questions_asked and len(payload.technical_summary.strip()) < 40:
        raise HTTPException(
            status_code=422,
            detail="Add at least one question asked, or a more detailed technical summary.",
        )
    check_and_record_rate_limit(
        db,
        bucket_key=f"interview_create:{user.id}",
        limit=5,
        window_seconds=86400,
        error_message="You can share up to 5 interview experiences per day.",
    )
    fingerprint = content_fingerprint(company.id, payload.position_title, payload.technical_summary)
    ensure_not_duplicate(db, InterviewExperience, company.id, fingerprint, {"HIDDEN"})

    item = InterviewExperience(
        company_id=company.id,
        position_id=position.id if position else None,
        user_id=user.id,
        membership_id=membership.id,
        verification_request_id=membership.active_verification_request_id,
        position_title=(position.title if position else payload.position_title).strip(),
        experience_level=payload.experience_level.strip(),
        interview_period=payload.interview_period.strip(),
        rounds_count=payload.rounds_count,
        difficulty=payload.difficulty,
        outcome=payload.outcome,
        topics=json.dumps(payload.topics),
        questions_asked=json.dumps(payload.questions_asked),
        technical_summary=payload.technical_summary.strip(),
        hr_experience=(payload.hr_experience or "").strip() or None,
        content_hash=fingerprint,
    )
    db.add(item)
    db.flush()
    log_audit(db, "INTERVIEW_SHARED", "INTERVIEW", item.id, actor_id=user.id,
              metadata={"company_slug": company.slug, "difficulty": payload.difficulty})
    db.commit()
    return serialize_interview(db, item)
