"""SQLAlchemy 2.0 ORM models for ReferLoop Company Verified Contributor System."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    account_email_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    account_email_masked: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    public_alias: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="USER")  # USER | MODERATOR | ADMIN
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    memberships: Mapped[list["CompanyMembership"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    verification_requests: Mapped[list["VerificationRequest"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", foreign_keys="VerificationRequest.user_id"
    )


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    short_name: Mapped[str] = mapped_column(String(40), nullable=False)
    industry: Mapped[str] = mapped_column(String(80), nullable=False)
    headquarters: Mapped[str] = mapped_column(String(120), nullable=False)
    website: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    overview: Mapped[str] = mapped_column(Text, nullable=False)
    employee_count_band: Mapped[str] = mapped_column(String(40), nullable=False, default="10,000+")
    brand_color: Mapped[str] = mapped_column(String(16), nullable=False, default="#2563EB")
    logo_monogram: Mapped[str] = mapped_column(String(6), nullable=False, default="RL")
    parent_company_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="SET NULL"), nullable=True
    )
    # INDEPENDENT | PARENT | SUBSIDIARY | ACQUIRED
    relationship_type: Mapped[str] = mapped_column(String(24), nullable=False, default="INDEPENDENT")
    relationship_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    parent_company: Mapped["Company | None"] = relationship(
        remote_side=[id], back_populates="subsidiaries"
    )
    subsidiaries: Mapped[list["Company"]] = relationship(back_populates="parent_company")
    domains: Mapped[list["CompanyDomain"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    memberships: Mapped[list["CompanyMembership"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    positions: Mapped[list["Position"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    referrals: Mapped[list["Referral"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    discussions: Mapped[list["Discussion"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )


class CompanyDomain(Base):
    __tablename__ = "company_domains"
    __table_args__ = (
        UniqueConstraint("company_id", "domain", name="uq_company_domain"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    domain: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_shared: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_ambiguous: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    requires_manual_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # ACTIVE | LEGACY | SUSPENDED
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    company: Mapped["Company"] = relationship(back_populates="domains")


class CompanyMembership(Base):
    __tablename__ = "company_memberships"
    __table_args__ = (
        UniqueConstraint("user_id", "company_id", name="uq_user_company_membership"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    badge_label: Mapped[str] = mapped_column(String(100), nullable=False)
    # CURRENT | FORMER
    employment_status: Mapped[str] = mapped_column(String(20), nullable=False, default="CURRENT")
    # PENDING | VERIFIED | EXPIRED | REVOKED
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING", index=True)
    verification_method: Mapped[str] = mapped_column(String(24), nullable=False, default="EMAIL_OTP")
    active_verification_request_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    work_email_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="memberships")
    company: Mapped["Company"] = relationship(back_populates="memberships")
    history: Mapped[list["VerificationHistory"]] = relationship(
        back_populates="membership", cascade="all, delete-orphan"
    )


class VerificationRequest(Base):
    __tablename__ = "verification_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    work_email_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    work_email_masked: Mapped[str] = mapped_column(String(120), nullable=False)
    domain: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    employment_status: Mapped[str] = mapped_column(String(20), nullable=False, default="CURRENT")
    # EMAIL_OTP | MANUAL
    method: Mapped[str] = mapped_column(String(24), nullable=False, default="EMAIL_OTP")
    # OTP_SENT | PENDING_MANUAL_REVIEW | VERIFIED | REJECTED | EXPIRED | CANCELLED
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="OTP_SENT", index=True)
    ambiguity_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ambiguity_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(back_populates="verification_requests", foreign_keys=[user_id])
    company: Mapped["Company"] = relationship()
    otp_tokens: Mapped[list["OtpToken"]] = relationship(
        back_populates="request", cascade="all, delete-orphan"
    )


class OtpToken(Base):
    __tablename__ = "otp_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    verification_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("verification_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    otp_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    request: Mapped["VerificationRequest"] = relationship(back_populates="otp_tokens")


class VerificationHistory(Base):
    __tablename__ = "verification_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    membership_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("company_memberships.id", ondelete="SET NULL"), nullable=True
    )
    verification_request_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("verification_requests.id", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    detail: Mapped[str] = mapped_column(Text, nullable=False)
    actor_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    membership: Mapped["CompanyMembership | None"] = relationship(back_populates="history")
    company: Mapped["Company"] = relationship()


class Position(Base):
    __tablename__ = "positions"
    __table_args__ = (
        UniqueConstraint("company_id", "slug", name="uq_company_position_slug"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    department: Mapped[str] = mapped_column(String(80), nullable=False)
    required_experience: Mapped[str] = mapped_column(String(60), nullable=False)
    technical_skills: Mapped[str] = mapped_column(Text, nullable=False)  # JSON array
    responsibilities: Mapped[str] = mapped_column(Text, nullable=False)
    interview_process: Mapped[str] = mapped_column(Text, nullable=False)
    salary_range: Mapped[str] = mapped_column(String(100), nullable=False, default="Not disclosed")
    work_arrangement: Mapped[str] = mapped_column(String(40), nullable=False, default="Hybrid")
    career_progression: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # PUBLISHED | ARCHIVED
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PUBLISHED")
    created_by_membership_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("company_memberships.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    company: Mapped["Company"] = relationship(back_populates="positions")
    revisions: Mapped[list["PositionRevision"]] = relationship(
        back_populates="position", cascade="all, delete-orphan"
    )
    reviews: Mapped[list["PositionReview"]] = relationship(
        back_populates="position", cascade="all, delete-orphan"
    )


class PositionRevision(Base):
    __tablename__ = "position_revisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("positions.id", ondelete="CASCADE"), nullable=True
    )
    membership_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("company_memberships.id", ondelete="CASCADE"), nullable=False
    )
    verification_request_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    # CREATE | UPDATE
    change_type: Mapped[str] = mapped_column(String(16), nullable=False)
    proposed_data: Mapped[str] = mapped_column(Text, nullable=False)  # JSON object
    change_summary: Mapped[str] = mapped_column(String(280), nullable=False)
    # PENDING | APPROVED | REJECTED
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING", index=True)
    moderator_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    position: Mapped["Position | None"] = relationship(back_populates="revisions")
    company: Mapped["Company"] = relationship()
    membership: Mapped["CompanyMembership"] = relationship()


class Referral(Base):
    __tablename__ = "referrals"
    __table_args__ = (
        Index("ix_referral_company_status", "company_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("positions.id", ondelete="SET NULL"), nullable=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    membership_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("company_memberships.id", ondelete="CASCADE"), nullable=False
    )
    verification_request_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    department: Mapped[str] = mapped_column(String(80), nullable=False)
    location: Mapped[str] = mapped_column(String(100), nullable=False)
    experience_required: Mapped[str] = mapped_column(String(60), nullable=False)
    work_arrangement: Mapped[str] = mapped_column(String(40), nullable=False, default="Hybrid")
    job_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    application_instructions: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    # ACTIVE | FLAGGED | CLOSED | REMOVED
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE", index=True)
    report_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    company: Mapped["Company"] = relationship(back_populates="referrals")
    position: Mapped["Position | None"] = relationship()
    user: Mapped["User"] = relationship()
    membership: Mapped["CompanyMembership"] = relationship()


class PositionReview(Base):
    __tablename__ = "position_reviews"
    __table_args__ = (
        Index("ix_review_company_position_status", "company_id", "position_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("positions.id", ondelete="CASCADE"), nullable=True, index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    membership_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("company_memberships.id", ondelete="CASCADE"), nullable=False
    )
    verification_request_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    # CURRENT | FORMER
    employment_status: Mapped[str] = mapped_column(String(20), nullable=False)
    tenure_label: Mapped[str] = mapped_column(String(40), nullable=False, default="1-2 years")
    headline: Mapped[str] = mapped_column(String(160), nullable=False)
    pros: Mapped[str] = mapped_column(Text, nullable=False)
    cons: Mapped[str] = mapped_column(Text, nullable=False)
    advice: Mapped[str | None] = mapped_column(Text, nullable=True)

    technical_environment: Mapped[int] = mapped_column(Integer, nullable=False)
    actual_responsibilities: Mapped[int] = mapped_column(Integer, nullable=False)
    work_life_balance: Mapped[int] = mapped_column(Integer, nullable=False)
    salary_benefits: Mapped[int] = mapped_column(Integer, nullable=False)
    management: Mapped[int] = mapped_column(Integer, nullable=False)
    learning_opportunities: Mapped[int] = mapped_column(Integer, nullable=False)
    career_growth: Mapped[int] = mapped_column(Integer, nullable=False)
    work_pressure: Mapped[int] = mapped_column(Integer, nullable=False)  # 1=low pressure(great) to 5=high? Clarified in UI as rating 1-5 where 5=Manageable
    overall_rating: Mapped[float] = mapped_column(Float, nullable=False)

    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    # PUBLISHED | FLAGGED | HIDDEN
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PUBLISHED", index=True)
    report_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    company: Mapped["Company"] = relationship()
    position: Mapped["Position | None"] = relationship(back_populates="reviews")
    membership: Mapped["CompanyMembership"] = relationship()


class Discussion(Base):
    __tablename__ = "discussions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("positions.id", ondelete="SET NULL"), nullable=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    membership_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("company_memberships.id", ondelete="CASCADE"), nullable=False
    )
    verification_request_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    # DISCUSSION | INTERVIEW_EXPERIENCE | INTERVIEW_QUESTION | SALARY_INSIGHT
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="DISCUSSION", index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    salary_amount_text: Mapped[str | None] = mapped_column(String(100), nullable=True)
    interview_outcome: Mapped[str | None] = mapped_column(String(40), nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # PUBLISHED | FLAGGED | HIDDEN
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PUBLISHED", index=True)
    report_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    company: Mapped["Company"] = relationship(back_populates="discussions")
    position: Mapped["Position | None"] = relationship()
    user: Mapped["User"] = relationship()
    membership: Mapped["CompanyMembership"] = relationship()
    comments: Mapped[list["DiscussionComment"]] = relationship(
        back_populates="discussion", cascade="all, delete-orphan"
    )
    votes: Mapped[list["DiscussionVote"]] = relationship(
        back_populates="discussion", cascade="all, delete-orphan"
    )


class DiscussionComment(Base):
    __tablename__ = "discussion_comments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    discussion_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("discussions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    membership_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("company_memberships.id", ondelete="CASCADE"), nullable=False
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PUBLISHED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    discussion: Mapped["Discussion"] = relationship(back_populates="comments")
    user: Mapped["User"] = relationship()
    membership: Mapped["CompanyMembership"] = relationship()


class DiscussionVote(Base):
    __tablename__ = "discussion_votes"
    __table_args__ = (
        UniqueConstraint("discussion_id", "user_id", name="uq_discussion_user_vote"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    discussion_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("discussions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    value: Mapped[int] = mapped_column(Integer, nullable=False)  # +1 or -1
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    discussion: Mapped["Discussion"] = relationship(back_populates="votes")


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    reporter_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=True
    )
    # REFERRAL | REVIEW | DISCUSSION
    target_type: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    target_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    # FAKE_REFERRAL | SPAM | IMPERSONATION | HARASSMENT | MISLEADING
    reason: Mapped[str] = mapped_column(String(40), nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # OPEN | RESOLVED | DISMISSED
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="OPEN", index=True)
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Appeal(Base):
    __tablename__ = "appeals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # VERIFICATION_REVOCATION | CONTENT_MODERATION
    appeal_type: Mapped[str] = mapped_column(String(32), nullable=False)
    target_id: Mapped[str] = mapped_column(String(36), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    # PENDING | APPROVED | REJECTED
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING", index=True)
    moderator_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    actor_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    target_type: Mapped[str] = mapped_column(String(32), nullable=False)
    target_id: Mapped[str] = mapped_column(String(64), nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class RateLimitEvent(Base):
    __tablename__ = "rate_limit_events"
    __table_args__ = (
        Index("ix_ratelimit_key_created", "bucket_key", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    bucket_key: Mapped[str] = mapped_column(String(160), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class InterviewExperience(Base):
    """Structured interview report shared by a verified employee of the company."""

    __tablename__ = "interview_experiences"
    __table_args__ = (
        Index("ix_interview_company_status", "company_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("positions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    membership_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("company_memberships.id", ondelete="CASCADE"), nullable=False
    )
    verification_request_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    position_title: Mapped[str] = mapped_column(String(120), nullable=False)
    experience_level: Mapped[str] = mapped_column(String(60), nullable=False)
    interview_period: Mapped[str] = mapped_column(String(40), nullable=False)  # e.g. "Nov 2026"
    rounds_count: Mapped[int] = mapped_column(Integer, nullable=False)
    # EASY | MEDIUM | HARD
    difficulty: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    # OFFER | REJECTED | PENDING | WITHDREW | None
    outcome: Mapped[str | None] = mapped_column(String(20), nullable=True)
    topics: Mapped[str] = mapped_column(Text, nullable=False, default="[]")  # JSON array
    questions_asked: Mapped[str] = mapped_column(Text, nullable=False, default="[]")  # JSON array
    technical_summary: Mapped[str] = mapped_column(Text, nullable=False)
    hr_experience: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    helpful_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # PUBLISHED | FLAGGED | HIDDEN
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PUBLISHED", index=True)
    report_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    company: Mapped["Company"] = relationship()
    position: Mapped["Position | None"] = relationship()
    membership: Mapped["CompanyMembership"] = relationship()
