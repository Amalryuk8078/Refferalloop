"""Company directory and community overview routes."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Company,
    CompanyMembership,
    Discussion,
    Position,
    PositionReview,
    Referral,
)
from app.schemas import (
    CompanyCardOut,
    CompanyDetailOut,
    CompanyDomainOut,
    CompanyRelationOut,
    TopPositionOut,
)
from app.services import compute_aggregate_rating

router = APIRouter(prefix="/api/companies", tags=["Companies"])


def _build_company_card(db: Session, company: Company) -> CompanyCardOut:
    now = datetime.now(timezone.utc)
    verified_count = db.scalar(
        select(func.count(CompanyMembership.id)).where(
            CompanyMembership.company_id == company.id,
            CompanyMembership.status == "VERIFIED",
            or_(CompanyMembership.expires_at.is_(None), CompanyMembership.expires_at > now),
        )
    ) or 0
    position_count = db.scalar(
        select(func.count(Position.id)).where(
            Position.company_id == company.id,
            Position.status == "PUBLISHED",
        )
    ) or 0
    referral_count = db.scalar(
        select(func.count(Referral.id)).where(
            Referral.company_id == company.id,
            Referral.status == "ACTIVE",
        )
    ) or 0
    review_count = db.scalar(
        select(func.count(PositionReview.id)).where(
            PositionReview.company_id == company.id,
            PositionReview.status == "PUBLISHED",
        )
    ) or 0
    discussion_count = db.scalar(
        select(func.count(Discussion.id)).where(
            Discussion.company_id == company.id,
            Discussion.status == "PUBLISHED",
        )
    ) or 0

    parent_name = None
    if company.parent_company_id:
        parent = db.get(Company, company.parent_company_id)
        if parent:
            parent_name = parent.name

    agg = compute_aggregate_rating(db, company.id)
    top_positions = []
    for p in db.scalars(
        select(Position).where(Position.company_id == company.id, Position.status == "PUBLISHED")
    ).all():
        pagg = compute_aggregate_rating(db, company.id, position_id=p.id)
        top_positions.append(TopPositionOut(id=p.id, title=p.title, rating=pagg.overall_average))
    top_positions.sort(key=lambda t: (t.rating is None, -(t.rating or 0), t.title))

    return CompanyCardOut(
        overall_rating=agg.overall_average,
        work_life_balance_rating=(agg.categories or {}).get("work_life_balance"),
        top_positions=top_positions[:3],
        id=company.id,
        slug=company.slug,
        name=company.name,
        short_name=company.short_name,
        industry=company.industry,
        headquarters=company.headquarters,
        website=company.website,
        overview=company.overview,
        employee_count_band=company.employee_count_band,
        brand_color=company.brand_color,
        logo_monogram=company.logo_monogram,
        relationship_type=company.relationship_type,
        relationship_note=company.relationship_note,
        parent_company_name=parent_name,
        verified_contributor_count=verified_count,
        position_count=position_count,
        active_referral_count=referral_count,
        published_review_count=review_count,
        discussion_count=discussion_count,
    )


@router.get("", response_model=list[CompanyCardOut])
def list_companies(
    q: str | None = Query(default=None),
    industry: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = select(Company).where(Company.is_active.is_(True)).order_by(Company.name.asc())
    if q and q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Company.name.ilike(like),
                Company.short_name.ilike(like),
                Company.industry.ilike(like),
            )
        )
    if industry and industry.strip():
        stmt = stmt.where(Company.industry.ilike(f"%{industry.strip()}%"))
    companies = list(db.scalars(stmt).all())
    return [_build_company_card(db, c) for c in companies]


@router.get("/{slug}", response_model=CompanyDetailOut)
def get_company_detail(slug: str, db: Session = Depends(get_db)):
    company = db.scalar(select(Company).where(Company.slug == slug.lower(), Company.is_active.is_(True)))
    if not company:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Company not found.")

    card = _build_company_card(db, company)
    domains = [
        CompanyDomainOut(
            id=d.id,
            domain=d.domain,
            is_primary=d.is_primary,
            is_shared=d.is_shared,
            is_ambiguous=d.is_ambiguous,
            requires_manual_review=d.requires_manual_review,
            status=d.status,
            notes=d.notes,
        )
        for d in sorted(company.domains, key=lambda x: (not x.is_primary, x.domain))
    ]
    parent_rel = None
    if company.parent_company_id:
        p = db.get(Company, company.parent_company_id)
        if p:
            parent_rel = CompanyRelationOut(
                id=p.id, slug=p.slug, name=p.name, relationship_type=p.relationship_type
            )
    subs = [
        CompanyRelationOut(
            id=s.id, slug=s.slug, name=s.name, relationship_type=s.relationship_type
        )
        for s in company.subsidiaries
        if s.is_active
    ]
    agg = compute_aggregate_rating(db, company.id, position_id=None)

    return CompanyDetailOut(
        **card.model_dump(exclude={"top_positions"}),
        top_positions=card.top_positions,
        domains=domains,
        parent_company=parent_rel,
        subsidiaries=subs,
        aggregate_rating=agg,
    )
