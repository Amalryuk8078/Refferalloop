"""Company-specific referral opportunities published by current verified employees."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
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
from app.models import Company, CompanyMembership, Position, Referral, User
from app.permissions import CompanyPermission, require_company_permission
from app.schemas import ReferralCreateRequest, ReferralOut
from app.security import content_fingerprint
from app.services import ensure_not_duplicate, get_company_position

router = APIRouter(prefix="/api/companies/{slug}/referrals", tags=["Referrals"])


def serialize_referral(db: Session, company: Company, r: Referral, viewer: User | None) -> ReferralOut:
    membership = db.get(CompanyMembership, r.membership_id)
    author = db.get(User, r.user_id)
    position = db.get(Position, r.position_id) if r.position_id else None
    return ReferralOut(
        id=r.id,
        company_id=company.id,
        company_slug=company.slug,
        company_name=company.name,
        position_id=r.position_id,
        position_title=position.title if position else None,
        title=r.title,
        department=r.department,
        location=r.location,
        experience_required=r.experience_required,
        work_arrangement=r.work_arrangement,
        job_code=r.job_code,
        description=r.description,
        application_instructions=r.application_instructions,
        contributor_alias=author.public_alias if author else "Contributor",
        badge_label=membership.badge_label if membership else "Verified Employee",
        employment_status=membership.employment_status if membership else "CURRENT",
        status=r.status,
        report_count=r.report_count,
        is_mine=bool(viewer and viewer.id == r.user_id),
        expires_at=ensure_utc(r.expires_at),
        created_at=ensure_utc(r.created_at),
    )


@router.get("", response_model=list[ReferralOut])
def list_referrals(
    slug: str,
    position_id: str | None = None,
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    company = get_company_by_slug(db, slug)
    now = datetime.now(timezone.utc)
    stmt = (
        select(Referral)
        .where(
            Referral.company_id == company.id,
            Referral.status == "ACTIVE",
            or_(Referral.expires_at.is_(None), Referral.expires_at > now),
        )
        .order_by(Referral.created_at.desc())
    )
    if position_id:
        stmt = stmt.where(Referral.position_id == position_id)
    return [serialize_referral(db, company, r, viewer) for r in db.scalars(stmt).all()]


@router.post("", response_model=ReferralOut, status_code=status.HTTP_201_CREATED)
def create_referral(
    slug: str,
    payload: ReferralCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    company = get_company_by_slug(db, slug)
    membership = require_company_permission(db, user, company, CompanyPermission.PUBLISH_REFERRAL)
    get_company_position(db, company, payload.position_id)

    check_and_record_rate_limit(
        db,
        bucket_key=f"referral_create:{user.id}:{company.id}",
        limit=5,
        window_seconds=86400,
        error_message="You can publish up to 5 referrals per day for this company.",
    )

    fingerprint = content_fingerprint(company.id, payload.title, payload.description)
    ensure_not_duplicate(db, Referral, company.id, fingerprint, {"REMOVED", "CLOSED"})

    referral = Referral(
        company_id=company.id,
        position_id=payload.position_id,
        user_id=user.id,
        membership_id=membership.id,
        verification_request_id=membership.active_verification_request_id,
        title=payload.title.strip(),
        department=payload.department.strip(),
        location=payload.location.strip(),
        experience_required=payload.experience_required.strip(),
        work_arrangement=payload.work_arrangement.strip(),
        job_code=(payload.job_code or "").strip() or None,
        description=payload.description.strip(),
        application_instructions=payload.application_instructions.strip(),
        content_hash=fingerprint,
        status="ACTIVE",
        expires_at=datetime.now(timezone.utc) + timedelta(days=payload.expires_in_days),
    )
    db.add(referral)
    db.flush()
    log_audit(db, "REFERRAL_PUBLISHED", "REFERRAL", referral.id, actor_id=user.id,
              metadata={"company_slug": company.slug, "membership_id": membership.id})
    db.commit()
    return serialize_referral(db, company, referral, user)


@router.post("/{referral_id}/close", response_model=ReferralOut)
def close_referral(
    slug: str,
    referral_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    company = get_company_by_slug(db, slug)
    referral = db.get(Referral, referral_id)
    if not referral or referral.company_id != company.id:
        raise HTTPException(status_code=404, detail="Referral not found.")
    if referral.user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the publisher can close this referral.")
    referral.status = "CLOSED"
    log_audit(db, "REFERRAL_CLOSED", "REFERRAL", referral.id, actor_id=user.id)
    db.commit()
    return serialize_referral(db, company, referral, user)
