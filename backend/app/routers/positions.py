"""Company position directory and moderated, versioned position contributions."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit import log_audit
from app.database import get_db
from app.deps import check_and_record_rate_limit, ensure_utc, get_company_by_slug, get_current_user
from app.models import Company, CompanyMembership, Position, PositionReview, PositionRevision, User
from app.permissions import CompanyPermission, require_company_permission
from app.schemas import PositionOut, PositionRevisionOut, PositionSuggestRequest
from app.services import compute_aggregate_rating

router = APIRouter(prefix="/api/companies/{slug}/positions", tags=["Positions"])


def serialize_position(db: Session, company: Company, p: Position) -> PositionOut:
    review_count = db.scalar(
        select(func.count(PositionReview.id)).where(
            PositionReview.position_id == p.id, PositionReview.status == "PUBLISHED"
        )
    ) or 0
    return PositionOut(
        id=p.id,
        company_id=company.id,
        company_slug=company.slug,
        slug=p.slug,
        title=p.title,
        department=p.department,
        required_experience=p.required_experience,
        technical_skills=json.loads(p.technical_skills or "[]"),
        responsibilities=p.responsibilities,
        interview_process=p.interview_process,
        salary_range=p.salary_range,
        work_arrangement=p.work_arrangement,
        career_progression=p.career_progression,
        version=p.version,
        status=p.status,
        review_count=review_count,
        aggregate_rating=compute_aggregate_rating(db, company.id, position_id=p.id),
        updated_at=ensure_utc(p.updated_at),
    )


def serialize_revision(db: Session, r: PositionRevision) -> PositionRevisionOut:
    company = db.get(Company, r.company_id)
    membership = db.get(CompanyMembership, r.membership_id)
    return PositionRevisionOut(
        id=r.id,
        company_id=r.company_id,
        company_slug=company.slug if company else "",
        company_name=company.name if company else "",
        position_id=r.position_id,
        change_type=r.change_type,
        proposed_data=json.loads(r.proposed_data),
        change_summary=r.change_summary,
        badge_label=membership.badge_label if membership else "Verified Employee",
        status=r.status,
        moderator_note=r.moderator_note,
        created_at=ensure_utc(r.created_at),
    )


@router.get("", response_model=list[PositionOut])
def list_positions(slug: str, db: Session = Depends(get_db)):
    company = get_company_by_slug(db, slug)
    rows = db.scalars(
        select(Position)
        .where(Position.company_id == company.id, Position.status == "PUBLISHED")
        .order_by(Position.department.asc(), Position.title.asc())
    ).all()
    return [serialize_position(db, company, p) for p in rows]


@router.get("/{position_id}", response_model=PositionOut)
def get_position(slug: str, position_id: str, db: Session = Depends(get_db)):
    company = get_company_by_slug(db, slug)
    p = db.get(Position, position_id)
    if not p or p.company_id != company.id or p.status != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Position not found.")
    return serialize_position(db, company, p)


@router.get("/{position_id}/revisions", response_model=list[PositionRevisionOut])
def position_revision_history(slug: str, position_id: str, db: Session = Depends(get_db)):
    """Public version history of approved changes (contributors shown by badge only)."""
    company = get_company_by_slug(db, slug)
    rows = db.scalars(
        select(PositionRevision)
        .where(
            PositionRevision.company_id == company.id,
            PositionRevision.position_id == position_id,
            PositionRevision.status == "APPROVED",
        )
        .order_by(PositionRevision.created_at.desc())
    ).all()
    return [serialize_revision(db, r) for r in rows]


@router.post("/suggestions", response_model=PositionRevisionOut, status_code=status.HTTP_201_CREATED)
def suggest_position(
    slug: str,
    payload: PositionSuggestRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Propose a new position or an update. Nothing is published until a moderator approves."""
    company = get_company_by_slug(db, slug)
    membership = require_company_permission(db, user, company, CompanyPermission.SUGGEST_POSITION)

    check_and_record_rate_limit(
        db,
        bucket_key=f"position_suggest:{user.id}:{company.id}",
        limit=10,
        window_seconds=86400,
        error_message="You can submit up to 10 position suggestions per day for this company.",
    )

    change_type = "CREATE"
    if payload.position_id:
        position = db.get(Position, payload.position_id)
        if not position or position.company_id != company.id:
            raise HTTPException(status_code=404, detail="Position not found in this company's directory.")
        change_type = "UPDATE"
    else:
        dup = db.scalar(
            select(Position).where(
                Position.company_id == company.id,
                func.lower(Position.title) == payload.title.strip().lower(),
                Position.status == "PUBLISHED",
            )
        )
        if dup:
            raise HTTPException(
                status_code=409,
                detail=f"'{dup.title}' already exists. Suggest an update to the existing position instead.",
            )

    proposed = payload.model_dump(exclude={"position_id", "change_summary"})
    proposed["technical_skills"] = [s.strip() for s in proposed["technical_skills"] if s.strip()]

    pending_same = db.scalar(
        select(PositionRevision).where(
            PositionRevision.membership_id == membership.id,
            PositionRevision.status == "PENDING",
            PositionRevision.position_id == payload.position_id,
            PositionRevision.proposed_data == json.dumps(proposed, sort_keys=True),
        )
    )
    if pending_same:
        raise HTTPException(status_code=409, detail="An identical suggestion is already awaiting moderation.")

    revision = PositionRevision(
        company_id=company.id,
        position_id=payload.position_id,
        membership_id=membership.id,
        verification_request_id=membership.active_verification_request_id,
        change_type=change_type,
        proposed_data=json.dumps(proposed, sort_keys=True),
        change_summary=payload.change_summary.strip(),
        status="PENDING",
    )
    db.add(revision)
    db.flush()
    log_audit(
        db,
        "POSITION_SUGGESTED",
        "POSITION_REVISION",
        revision.id,
        actor_id=user.id,
        metadata={"company_slug": company.slug, "change_type": change_type},
    )
    db.commit()
    return serialize_revision(db, revision)


@router.get("/suggestions/mine", response_model=list[PositionRevisionOut])
def my_suggestions(slug: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    company = get_company_by_slug(db, slug)
    rows = db.scalars(
        select(PositionRevision)
        .join(CompanyMembership, CompanyMembership.id == PositionRevision.membership_id)
        .where(PositionRevision.company_id == company.id, CompanyMembership.user_id == user.id)
        .order_by(PositionRevision.created_at.desc())
    ).all()
    return [serialize_revision(db, r) for r in rows]
