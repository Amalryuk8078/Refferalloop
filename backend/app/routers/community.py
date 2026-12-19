"""Company community context: verified contributors and the viewer's company-scoped permissions."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import ensure_utc, get_company_by_slug, get_optional_user
from app.models import CompanyMembership, Discussion, InterviewExperience, PositionRevision, Referral, User
from app.permissions import permissions_for_membership
from app.schemas import ContributorOut, ViewerContextOut
from app.services import serialize_membership

router = APIRouter(prefix="/api/companies/{slug}", tags=["Community"])


@router.get("/contributors", response_model=list[ContributorOut])
def list_contributors(slug: str, db: Session = Depends(get_db)):
    """Verified contributors by public alias + badge.

    Reviews are excluded from contribution counts so that anonymous reviews
    cannot be correlated back to an alias.
    """
    company = get_company_by_slug(db, slug)
    now = datetime.now(timezone.utc)
    memberships = db.scalars(
        select(CompanyMembership)
        .where(
            CompanyMembership.company_id == company.id,
            CompanyMembership.status == "VERIFIED",
            or_(CompanyMembership.expires_at.is_(None), CompanyMembership.expires_at > now),
        )
        .order_by(CompanyMembership.verified_at.desc())
        .limit(100)
    ).all()
    out = []
    for m in memberships:
        user = db.get(User, m.user_id)
        count = sum(
            db.scalar(select(func.count(model.id)).where(model.membership_id == m.id, *extra)) or 0
            for model, extra in (
                (Referral, (Referral.status == "ACTIVE",)),
                (Discussion, (Discussion.status == "PUBLISHED",)),
                (InterviewExperience, (InterviewExperience.status == "PUBLISHED",)),
                (PositionRevision, (PositionRevision.status == "APPROVED",)),
            )
        )
        out.append(
            ContributorOut(
                contributor_alias=user.public_alias if user else "Contributor",
                badge_label=m.badge_label,
                employment_status=m.employment_status,
                verified_at=ensure_utc(m.verified_at),
                contribution_count=count,
            )
        )
    return out


@router.get("/viewer", response_model=ViewerContextOut)
def viewer_context(
    slug: str,
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    company = get_company_by_slug(db, slug)
    if viewer is None:
        return ViewerContextOut(authenticated=False)
    m = db.scalar(
        select(CompanyMembership).where(
            CompanyMembership.user_id == viewer.id, CompanyMembership.company_id == company.id
        )
    )
    summary = serialize_membership(m, company) if m else None
    perms = permissions_for_membership(m) if summary and summary.status == "VERIFIED" else []
    return ViewerContextOut(
        authenticated=True,
        membership=summary,
        permissions=perms,
        is_moderator=viewer.role in {"MODERATOR", "ADMIN"},
    )
