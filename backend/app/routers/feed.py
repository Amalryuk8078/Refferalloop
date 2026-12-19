"""Cross-company views: community feed and referral marketplace (read-only aggregations)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_optional_user
from app.models import Company, CompanyMembership, Discussion, InterviewExperience, PositionReview, Referral, User
from app.routers.discussions import serialize_discussion
from app.routers.referrals import serialize_referral
from pydantic import BaseModel

from app.schemas import DiscussionOut, ReferralOut

router = APIRouter(prefix="/api", tags=["Feed"])


@router.get("/feed", response_model=list[DiscussionOut])
def community_feed(
    category: str | None = None,
    sort: str = "new",
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Discussion)
        .join(Company, Company.id == Discussion.company_id)
        .where(Discussion.status == "PUBLISHED", Company.is_active.is_(True))
    )
    if category:
        stmt = stmt.where(Discussion.category == category.upper())
    if sort == "top":
        stmt = stmt.order_by(Discussion.score.desc(), Discussion.created_at.desc())
    else:
        stmt = stmt.order_by(Discussion.created_at.desc())
    out = []
    for d in db.scalars(stmt.limit(50)).all():
        out.append(serialize_discussion(db, db.get(Company, d.company_id), d, viewer))
    return out


@router.get("/referrals", response_model=list[ReferralOut])
def referral_marketplace(
    q: str | None = None,
    work_arrangement: str | None = None,
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    stmt = (
        select(Referral)
        .join(Company, Company.id == Referral.company_id)
        .where(
            Referral.status == "ACTIVE",
            Company.is_active.is_(True),
            or_(Referral.expires_at.is_(None), Referral.expires_at > now),
        )
        .order_by(Referral.created_at.desc())
    )
    if q and q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Referral.title.ilike(like), Referral.department.ilike(like),
                              Referral.description.ilike(like), Company.name.ilike(like)))
    if work_arrangement:
        stmt = stmt.where(Referral.work_arrangement.ilike(work_arrangement))
    return [
        serialize_referral(db, db.get(Company, r.company_id), r, viewer)
        for r in db.scalars(stmt.limit(100)).all()
    ]


class PlatformStats(BaseModel):
    companies: int
    verified_employees: int
    open_referrals: int
    reviews: int
    interviews: int
    discussions: int


@router.get("/stats", response_model=PlatformStats)
def platform_stats(db: Session = Depends(get_db)):
    """Public, aggregate-only counts for the landing page (no per-user data)."""
    now = datetime.now(timezone.utc)

    def count(stmt) -> int:
        return db.scalar(stmt) or 0

    return PlatformStats(
        companies=count(select(func.count(Company.id)).where(Company.is_active.is_(True))),
        verified_employees=count(
            select(func.count(func.distinct(CompanyMembership.user_id))).where(
                CompanyMembership.status == "VERIFIED",
                or_(CompanyMembership.expires_at.is_(None), CompanyMembership.expires_at > now),
            )
        ),
        open_referrals=count(
            select(func.count(Referral.id)).where(
                Referral.status == "ACTIVE", or_(Referral.expires_at.is_(None), Referral.expires_at > now)
            )
        ),
        reviews=count(select(func.count(PositionReview.id)).where(PositionReview.status == "PUBLISHED")),
        interviews=count(select(func.count(InterviewExperience.id)).where(InterviewExperience.status == "PUBLISHED")),
        discussions=count(select(func.count(Discussion.id)).where(Discussion.status == "PUBLISHED")),
    )


@router.get("/referrals/{referral_id}", response_model=ReferralOut)
def referral_detail(
    referral_id: str,
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    r = db.get(Referral, referral_id)
    if not r or r.status not in {"ACTIVE", "CLOSED"}:
        raise HTTPException(status_code=404, detail="Referral not found.")
    company = db.get(Company, r.company_id)
    if not company or not company.is_active:
        raise HTTPException(status_code=404, detail="Referral not found.")
    return serialize_referral(db, company, r, viewer)
