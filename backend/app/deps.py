"""Authentication, scoped RBAC permission checks, and sliding-window rate limiting."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Company, CompanyMembership, RateLimitEvent, User
from app.security import decode_access_token


def ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_optional_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User | None:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    if not payload:
        return None
    user = db.get(User, payload.get("sub"))
    if not user or not user.is_active:
        return None
    return user


def get_current_user(user: User | None = Depends(get_optional_user)) -> User:
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    return user


def require_moderator(user: User = Depends(get_current_user)) -> User:
    if user.role not in {"MODERATOR", "ADMIN"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Moderator or admin permissions required.",
        )
    return user


def get_company_by_slug(db: Session, slug: str) -> Company:
    company = db.scalar(select(Company).where(Company.slug == slug.lower(), Company.is_active.is_(True)))
    if not company:
        raise HTTPException(status_code=404, detail=f"Company '{slug}' not found.")
    return company


def check_and_record_rate_limit(
    db: Session,
    bucket_key: str,
    limit: int,
    window_seconds: int,
    error_message: str = "Rate limit exceeded. Please try again later.",
) -> None:
    """Sliding-window DB-backed rate limiter."""
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=window_seconds)
    count = db.scalar(
        select(func.count(RateLimitEvent.id)).where(
            RateLimitEvent.bucket_key == bucket_key,
            RateLimitEvent.created_at >= cutoff,
        )
    ) or 0
    if count >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=error_message,
        )
    db.add(RateLimitEvent(bucket_key=bucket_key, created_at=now))


def require_verified_membership(
    db: Session,
    user: User,
    company: Company,
) -> CompanyMembership:
    """Enforce strict company-scoped verification (TCS badge NEVER grants Infosys access)."""
    membership = db.scalar(
        select(CompanyMembership).where(
            CompanyMembership.user_id == user.id,
            CompanyMembership.company_id == company.id,
        )
    )
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"You must verify your {company.short_name} work email to contribute here.",
        )
    if membership.status == "REVOKED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Your {company.short_name} verification has been revoked. You may submit an appeal.",
        )
    now = datetime.now(timezone.utc)
    expires_at = ensure_utc(membership.expires_at)
    if membership.status == "VERIFIED" and expires_at and expires_at < now:
        membership.status = "EXPIRED"
        db.commit()
    if membership.status != "VERIFIED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Your {company.short_name} verification is {membership.status}. Please re-verify your official email.",
        )
    return membership
