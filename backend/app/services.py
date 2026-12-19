"""Shared domain services for ratings, badges, and membership serialization."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.deps import ensure_utc
from app.models import Company, CompanyDomain, CompanyMembership, PositionReview
from app.schemas import AggregateRatingOut, MembershipSummary


def make_badge_label(company: Company, employment_status: str) -> str:
    if employment_status == "FORMER":
        return f"Former Verified {company.short_name} Employee"
    return f"Verified {company.short_name} Employee"


def serialize_membership(m: CompanyMembership, company: Company) -> MembershipSummary:
    now = datetime.now(timezone.utc)
    expires_at = ensure_utc(m.expires_at)
    effective_status = m.status
    if effective_status == "VERIFIED" and expires_at and expires_at < now:
        effective_status = "EXPIRED"
    return MembershipSummary(
        id=m.id,
        company_id=m.company_id,
        company_slug=company.slug,
        company_name=company.name,
        badge_label=m.badge_label,
        employment_status=m.employment_status,
        status=effective_status,
        verification_method=m.verification_method,
        verified_at=ensure_utc(m.verified_at),
        expires_at=expires_at,
        revoked_reason=m.revoked_reason,
    )


def compute_aggregate_rating(
    db: Session,
    company_id: str,
    position_id: str | None = None,
) -> AggregateRatingOut:
    stmt = select(PositionReview).where(
        PositionReview.company_id == company_id,
        PositionReview.status == "PUBLISHED",
    )
    if position_id is not None:
        stmt = stmt.where(PositionReview.position_id == position_id)

    reviews = list(db.scalars(stmt).all())
    count = len(reviews)
    current_count = sum(1 for r in reviews if r.employment_status == "CURRENT")
    former_count = sum(1 for r in reviews if r.employment_status == "FORMER")
    min_req = settings.min_reviews_for_aggregate

    if count < min_req:
        return AggregateRatingOut(
            eligible=False,
            review_count=count,
            min_required=min_req,
            overall_average=None,
            categories=None,
            current_employee_count=current_count,
            former_employee_count=former_count,
        )

    def avg(attr: str) -> float:
        return round(sum(getattr(r, attr) for r in reviews) / count, 2)

    categories = {
        "technical_environment": avg("technical_environment"),
        "actual_responsibilities": avg("actual_responsibilities"),
        "work_life_balance": avg("work_life_balance"),
        "salary_benefits": avg("salary_benefits"),
        "management": avg("management"),
        "learning_opportunities": avg("learning_opportunities"),
        "career_growth": avg("career_growth"),
        "work_pressure": avg("work_pressure"),
    }
    overall = round(sum(r.overall_rating for r in reviews) / count, 2)
    return AggregateRatingOut(
        eligible=True,
        review_count=count,
        min_required=min_req,
        overall_average=overall,
        categories=categories,
        current_employee_count=current_count,
        former_employee_count=former_count,
    )


def evaluate_domain_for_company(
    db: Session,
    company: Company,
    domain: str,
) -> tuple[CompanyDomain | None, bool, bool, str | None]:
    """
    Evaluate an email domain against a company's approved domain list.

    Returns (domain_record, requires_manual_review, ambiguity_flag, reason).
    Handles shared domains, subsidiaries, acquisitions, and unsupported domains safely.
    """
    domain_norm = domain.strip().lower()
    matching_for_company = db.scalar(
        select(CompanyDomain).where(
            CompanyDomain.company_id == company.id,
            CompanyDomain.domain == domain_norm,
        )
    )

    if matching_for_company is None:
        # Check if this domain belongs to a parent or subsidiary company
        other_domains = list(
            db.scalars(select(CompanyDomain).where(CompanyDomain.domain == domain_norm)).all()
        )
        if other_domains:
            other_names = []
            for od in other_domains:
                other_co = db.get(Company, od.company_id)
                if other_co:
                    other_names.append(other_co.short_name)
            return (
                None,
                True,
                True,
                (
                    f"Domain '{domain_norm}' is registered to {', '.join(other_names)}, "
                    f"not directly to {company.short_name}. Manual verification is required "
                    f"to confirm subsidiary/acquisition affiliation."
                ),
            )
        return (
            None,
            True,
            True,
            (
                f"Domain '{domain_norm}' is not on the approved domain list for "
                f"{company.short_name}. Your request has been queued for manual review."
            ),
        )

    if matching_for_company.status == "SUSPENDED":
        return (
            matching_for_company,
            True,
            True,
            f"Domain '{domain_norm}' is currently suspended and requires manual verification.",
        )

    if matching_for_company.status == "LEGACY":
        return (
            matching_for_company,
            True,
            True,
            f"Domain '{domain_norm}' is a legacy/acquired domain. Manual verification is required to confirm current status.",
        )

    if matching_for_company.is_shared:
        return (
            matching_for_company,
            True,
            True,
            (
                f"Domain '{domain_norm}' is shared across parent/subsidiary entities. "
                f"Manual confirmation is required before issuing a {company.short_name} badge."
            ),
        )

    if matching_for_company.is_ambiguous or matching_for_company.requires_manual_review:
        return (
            matching_for_company,
            True,
            True,
            matching_for_company.notes
            or f"Domain '{domain_norm}' is flagged for manual review for {company.short_name}.",
        )

    # Active unambiguous approved domain — check whether another company *also* claims it as
    # an unshared, active domain. Entries explicitly marked is_shared on a subsidiary are
    # secondary claims and do not make the owning company's own domain ambiguous.
    conflicting = db.scalar(
        select(func.count(CompanyDomain.id)).where(
            CompanyDomain.domain == domain_norm,
            CompanyDomain.status == "ACTIVE",
            CompanyDomain.is_shared.is_(False),
            CompanyDomain.company_id != company.id,
        )
    ) or 0
    if conflicting:
        return (
            matching_for_company,
            True,
            True,
            (
                f"Domain '{domain_norm}' is linked to multiple companies. "
                "Manual review is required to assign the exact company badge."
            ),
        )

    return (matching_for_company, False, False, None)


# ---------------------------------------------------------------------------
# Contribution helpers (duplicate detection, position lookup, expiry sweep)
# ---------------------------------------------------------------------------

from fastapi import HTTPException  # noqa: E402

from app.models import Discussion, InterviewExperience, Position, Referral  # noqa: E402


def get_company_position(db: Session, company: Company, position_id: str | None) -> Position | None:
    """Resolve an optional position, ensuring it belongs to *this* company."""
    if not position_id:
        return None
    position = db.get(Position, position_id)
    if not position or position.company_id != company.id or position.status != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Position not found in this company's directory.")
    return position


def ensure_not_duplicate(db: Session, model, company_id: str, content_hash: str, removed_statuses: set[str]) -> None:
    """Reject content whose normalized fingerprint already exists for the company."""
    existing = db.scalar(
        select(model.id).where(
            model.company_id == company_id,
            model.content_hash == content_hash,
            model.status.not_in(removed_statuses),
        )
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail="Duplicate content detected. Very similar content has already been posted in this community.",
        )


def sweep_expired_memberships(db: Session) -> int:
    """Mark VERIFIED memberships whose expiry has passed as EXPIRED. Returns rows changed."""
    from app.audit import log_verification_event

    now = datetime.now(timezone.utc)
    rows = list(
        db.scalars(
            select(CompanyMembership).where(
                CompanyMembership.status == "VERIFIED",
                CompanyMembership.expires_at.is_not(None),
            )
        ).all()
    )
    changed = 0
    for m in rows:
        exp = ensure_utc(m.expires_at)
        if exp and exp < now:
            m.status = "EXPIRED"
            log_verification_event(
                db,
                user_id=m.user_id,
                company_id=m.company_id,
                membership_id=m.id,
                event_type="EXPIRED",
                detail="Verification expired. Re-verify your official email to restore contributor access.",
            )
            changed += 1
    if changed:
        db.commit()
    return changed


CONTENT_MODELS = {
    "REFERRAL": Referral,
    "REVIEW": PositionReview,
    "DISCUSSION": Discussion,
    "INTERVIEW": InterviewExperience,
}
VISIBLE_STATUS = {"REFERRAL": "ACTIVE", "REVIEW": "PUBLISHED", "DISCUSSION": "PUBLISHED", "INTERVIEW": "PUBLISHED"}
REMOVED_STATUS = {"REFERRAL": "REMOVED", "REVIEW": "HIDDEN", "DISCUSSION": "HIDDEN", "INTERVIEW": "HIDDEN"}


def issue_verified_membership(
    db: Session,
    company: Company,
    req,
    method: str,
    actor_id: str | None,
) -> tuple[CompanyMembership, bool]:
    """Create or refresh the company-scoped membership for a completed verification request.

    Returns (membership, is_reverification). The badge is always bound to ``company``.
    """
    from datetime import timedelta

    from app.audit import log_audit, log_verification_event

    now = datetime.now(timezone.utc)
    membership = db.scalar(
        select(CompanyMembership).where(
            CompanyMembership.user_id == req.user_id,
            CompanyMembership.company_id == company.id,
        )
    )
    is_reverification = membership is not None and membership.verified_at is not None
    expires_at = now + timedelta(days=settings.membership_expiry_days)
    badge = make_badge_label(company, req.employment_status)

    if membership is None:
        membership = CompanyMembership(user_id=req.user_id, company_id=company.id, badge_label=badge)
        db.add(membership)
    membership.badge_label = badge
    membership.employment_status = req.employment_status
    membership.status = "VERIFIED"
    membership.verification_method = method
    membership.active_verification_request_id = req.id
    membership.work_email_hash = req.work_email_hash
    membership.verified_at = now
    membership.expires_at = expires_at
    membership.revoked_at = None
    membership.revoked_reason = None
    db.flush()

    req.status = "VERIFIED"
    req.completed_at = now

    event_type = "REVERIFIED" if is_reverification else ("OTP_VERIFIED" if method == "EMAIL_OTP" else "MANUAL_APPROVED")
    via = "email OTP" if method == "EMAIL_OTP" else "manual moderator review"
    log_verification_event(
        db,
        user_id=req.user_id,
        company_id=company.id,
        membership_id=membership.id,
        verification_request_id=req.id,
        event_type=event_type,
        detail=f"Issued '{badge}' via {via} ({req.domain}). Expires {expires_at.date().isoformat()}.",
        actor_id=actor_id,
    )
    log_audit(
        db,
        action=event_type,
        target_type="COMPANY_MEMBERSHIP",
        target_id=membership.id,
        actor_id=actor_id,
        metadata={"company_slug": company.slug, "badge": badge, "employment_status": req.employment_status},
    )
    return membership, is_reverification
