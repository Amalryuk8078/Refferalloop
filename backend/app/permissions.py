"""Role-based permission system.

Two independent layers:

1. Global platform role on ``User.role``: USER | MODERATOR | ADMIN.
   Governs moderation queues, revocation, company directory admin.

2. Company-scoped contributor permissions, derived from the user's
   ``CompanyMembership`` for *that specific company*. A TCS membership
   never grants anything at Infosys. The membership must be VERIFIED and
   not expired; some actions additionally require CURRENT employment.
"""

from __future__ import annotations

from enum import Enum

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.deps import require_verified_membership
from app.models import Company, CompanyMembership, User


class CompanyPermission(str, Enum):
    PUBLISH_REFERRAL = "referral.publish"
    SUGGEST_POSITION = "position.suggest"
    WRITE_REVIEW = "review.write"
    POST_DISCUSSION = "discussion.post"  # discussions, interview experiences/questions, salary insights
    SHARE_INTERVIEW = "interview.share"
    COMMENT = "discussion.comment"
    VOTE = "discussion.vote"


# Permissions that only CURRENT employees hold. A former employee can no
# longer refer candidates, so referral publishing is restricted.
CURRENT_ONLY: frozenset[CompanyPermission] = frozenset({CompanyPermission.PUBLISH_REFERRAL})

GLOBAL_ROLES = ("USER", "MODERATOR", "ADMIN")


def require_company_permission(
    db: Session,
    user: User,
    company: Company,
    permission: CompanyPermission,
) -> CompanyMembership:
    """Return the verified membership backing ``permission`` or raise 403."""
    membership = require_verified_membership(db, user, company)
    if permission in CURRENT_ONLY and membership.employment_status != "CURRENT":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Only current verified {company.short_name} employees can perform this action.",
        )
    return membership


def permissions_for_membership(membership: CompanyMembership | None) -> list[str]:
    """List the company-scoped permissions a membership currently grants (for UI hints)."""
    if membership is None or membership.status != "VERIFIED":
        return []
    perms = []
    for p in CompanyPermission:
        if p in CURRENT_ONLY and membership.employment_status != "CURRENT":
            continue
        perms.append(p.value)
    return perms
