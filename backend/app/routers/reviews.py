"""Company and position-specific reviews. Reviewer identity is never exposed."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import log_audit
from app.database import get_db
from app.deps import check_and_record_rate_limit, ensure_utc, get_company_by_slug, get_current_user
from app.models import Company, CompanyMembership, Position, PositionReview, User
from app.permissions import CompanyPermission, require_company_permission
from app.schemas import CompanyReviewsResponse, ReviewCreateRequest, ReviewOut
from app.security import content_fingerprint
from app.services import compute_aggregate_rating, ensure_not_duplicate, get_company_position

router = APIRouter(prefix="/api/companies/{slug}/reviews", tags=["Reviews"])

RATING_FIELDS = (
    "technical_environment",
    "actual_responsibilities",
    "work_life_balance",
    "salary_benefits",
    "management",
    "learning_opportunities",
    "career_growth",
    "work_pressure",
)


def serialize_review(db: Session, company: Company, r: PositionReview) -> ReviewOut:
    membership = db.get(CompanyMembership, r.membership_id)
    position = db.get(Position, r.position_id) if r.position_id else None
    badge = membership.badge_label if membership else f"Verified {company.short_name} Employee"
    return ReviewOut(
        id=r.id,
        company_id=company.id,
        company_slug=company.slug,
        position_id=r.position_id,
        position_title=position.title if position else None,
        employment_status=r.employment_status,
        tenure_label=r.tenure_label,
        headline=r.headline,
        pros=r.pros,
        cons=r.cons,
        advice=r.advice,
        overall_rating=r.overall_rating,
        badge_label=badge,
        status=r.status,
        created_at=ensure_utc(r.created_at),
        **{f: getattr(r, f) for f in RATING_FIELDS},
    )


@router.get("", response_model=CompanyReviewsResponse)
def list_reviews(slug: str, position_id: str | None = None, db: Session = Depends(get_db)):
    company = get_company_by_slug(db, slug)
    stmt = (
        select(PositionReview)
        .where(PositionReview.company_id == company.id, PositionReview.status == "PUBLISHED")
        .order_by(PositionReview.created_at.desc())
    )
    if position_id:
        stmt = stmt.where(PositionReview.position_id == position_id)
    reviews = [serialize_review(db, company, r) for r in db.scalars(stmt).all()]
    return CompanyReviewsResponse(
        aggregate=compute_aggregate_rating(db, company.id, position_id=position_id),
        reviews=reviews,
    )


@router.post("", response_model=ReviewOut, status_code=status.HTTP_201_CREATED)
def create_review(
    slug: str,
    payload: ReviewCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    company = get_company_by_slug(db, slug)
    membership = require_company_permission(db, user, company, CompanyPermission.WRITE_REVIEW)
    get_company_position(db, company, payload.position_id)

    # A FORMER employee may not claim to be CURRENT.
    if membership.employment_status == "FORMER" and payload.employment_status == "CURRENT":
        raise HTTPException(
            status_code=400,
            detail="Your verification is as a former employee; you cannot post as a current employee.",
        )

    # One review per membership per position (or per company when no position).
    existing = db.scalar(
        select(PositionReview.id).where(
            PositionReview.membership_id == membership.id,
            PositionReview.position_id.is_(None)
            if payload.position_id is None
            else PositionReview.position_id == payload.position_id,
            PositionReview.status != "HIDDEN",
        )
    )
    if existing:
        raise HTTPException(status_code=409, detail="You have already reviewed this position.")

    check_and_record_rate_limit(
        db,
        bucket_key=f"review_create:{user.id}",
        limit=5,
        window_seconds=86400,
        error_message="You can submit up to 5 reviews per day.",
    )

    fingerprint = content_fingerprint(company.id, payload.headline, payload.pros, payload.cons)
    ensure_not_duplicate(db, PositionReview, company.id, fingerprint, {"HIDDEN"})

    ratings = {f: getattr(payload, f) for f in RATING_FIELDS}
    overall = round(sum(ratings.values()) / len(ratings), 2)
    review = PositionReview(
        company_id=company.id,
        position_id=payload.position_id,
        user_id=user.id,
        membership_id=membership.id,
        verification_request_id=membership.active_verification_request_id,
        employment_status=payload.employment_status,
        tenure_label=payload.tenure_label.strip() or "Not specified",
        headline=payload.headline.strip(),
        pros=payload.pros.strip(),
        cons=payload.cons.strip(),
        advice=(payload.advice or "").strip() or None,
        overall_rating=overall,
        content_hash=fingerprint,
        status="PUBLISHED",
        **ratings,
    )
    db.add(review)
    db.flush()
    log_audit(db, "REVIEW_PUBLISHED", "REVIEW", review.id, actor_id=user.id,
              metadata={"company_slug": company.slug, "position_id": payload.position_id})
    db.commit()
    return serialize_review(db, company, review)
