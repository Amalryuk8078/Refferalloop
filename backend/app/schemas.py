"""Pydantic v2 request and response schemas (strict privacy boundary: zero raw email exposure)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


EmploymentStatus = Literal["CURRENT", "FORMER"]
# Interview experiences are a dedicated structured resource (see InterviewCreateRequest).
DiscussionCategory = Literal["DISCUSSION", "INTERVIEW_QUESTION", "SALARY_INSIGHT"]
ReportTargetType = Literal["REFERRAL", "REVIEW", "DISCUSSION", "INTERVIEW"]
ReportReason = Literal["FAKE_REFERRAL", "SPAM", "IMPERSONATION", "HARASSMENT", "MISLEADING"]
AppealType = Literal["VERIFICATION_REVOCATION", "CONTENT_MODERATION"]


# ---------- Auth ----------
class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=8, max_length=128)
    public_alias: str | None = Field(default=None, min_length=3, max_length=40)

    @field_validator("email")
    @classmethod
    def validate_email_shape(cls, v: str) -> str:
        s = v.strip().lower()
        if "@" not in s or "." not in s.rsplit("@", 1)[-1]:
            raise ValueError("Please provide a valid email address.")
        return s


class LoginRequest(BaseModel):
    email: str
    password: str


class MembershipSummary(BaseModel):
    id: str
    company_id: str
    company_slug: str
    company_name: str
    badge_label: str
    employment_status: str
    status: str
    verification_method: str
    verified_at: datetime | None = None
    expires_at: datetime | None = None
    revoked_reason: str | None = None


class UserMeResponse(BaseModel):
    id: str
    public_alias: str
    role: str
    account_email_masked: str
    created_at: datetime
    memberships: list[MembershipSummary] = []


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserMeResponse


# ---------- Companies ----------
class CompanyDomainOut(BaseModel):
    id: str
    domain: str
    is_primary: bool
    is_shared: bool
    is_ambiguous: bool
    requires_manual_review: bool
    status: str
    notes: str | None = None


class CompanyCardOut(BaseModel):
    id: str
    slug: str
    name: str
    short_name: str
    industry: str
    headquarters: str
    website: str
    overview: str
    employee_count_band: str
    brand_color: str
    logo_monogram: str
    relationship_type: str
    relationship_note: str | None = None
    parent_company_name: str | None = None
    verified_contributor_count: int = 0
    position_count: int = 0
    active_referral_count: int = 0
    published_review_count: int = 0
    discussion_count: int = 0
    # Only populated once the minimum legitimate review threshold is met
    overall_rating: float | None = None
    work_life_balance_rating: float | None = None
    top_positions: list["TopPositionOut"] = []


class TopPositionOut(BaseModel):
    id: str
    title: str
    rating: float | None = None


class CompanyRelationOut(BaseModel):
    id: str
    slug: str
    name: str
    relationship_type: str


class CompanyDetailOut(CompanyCardOut):
    domains: list[CompanyDomainOut] = []
    parent_company: CompanyRelationOut | None = None
    subsidiaries: list[CompanyRelationOut] = []
    aggregate_rating: "AggregateRatingOut | None" = None


# ---------- Verification ----------
class VerificationInitiateRequest(BaseModel):
    company_slug: str
    work_email: str = Field(..., min_length=5, max_length=160)
    employment_status: EmploymentStatus = "CURRENT"
    evidence_note: str | None = Field(default=None, max_length=800)

    @field_validator("work_email")
    @classmethod
    def validate_work_email(cls, v: str) -> str:
        s = v.strip().lower()
        if "@" not in s or "." not in s.rsplit("@", 1)[-1]:
            raise ValueError("Please enter a valid official company email address.")
        return s


class VerificationInitiateResponse(BaseModel):
    request_id: str
    company_slug: str
    company_name: str
    domain: str
    method: str  # EMAIL_OTP | MANUAL
    status: str
    ambiguity_flag: bool
    ambiguity_reason: str | None = None
    expires_at: datetime | None = None
    message: str
    # Provided only when EXPOSE_DEV_OTP=true in local development
    dev_otp_preview: str | None = None


class VerificationConfirmRequest(BaseModel):
    request_id: str
    otp_code: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


class VerificationHistoryOut(BaseModel):
    id: str
    company_id: str
    company_slug: str
    company_name: str
    event_type: str
    detail: str
    created_at: datetime


class VerificationRequestOut(BaseModel):
    id: str
    user_alias: str
    company_id: str
    company_slug: str
    company_name: str
    work_email_masked: str
    domain: str
    employment_status: str
    method: str
    status: str
    ambiguity_flag: bool
    ambiguity_reason: str | None = None
    evidence_note: str | None = None
    reviewer_note: str | None = None
    created_at: datetime
    completed_at: datetime | None = None


# ---------- Positions ----------
class PositionFields(BaseModel):
    title: str = Field(..., min_length=2, max_length=120)
    department: str = Field(..., min_length=2, max_length=80)
    required_experience: str = Field(..., min_length=1, max_length=60)
    technical_skills: list[str] = Field(default_factory=list, max_length=20)
    responsibilities: str = Field(..., min_length=10, max_length=2000)
    interview_process: str = Field(..., min_length=10, max_length=2000)
    salary_range: str = Field(default="Not disclosed", max_length=100)
    work_arrangement: str = Field(default="Hybrid", max_length=40)
    career_progression: str = Field(..., min_length=5, max_length=1000)


class PositionSuggestRequest(PositionFields):
    position_id: str | None = None
    change_summary: str = Field(..., min_length=5, max_length=280)


class AggregateRatingOut(BaseModel):
    eligible: bool
    review_count: int
    min_required: int
    overall_average: float | None = None
    categories: dict[str, float] | None = None
    current_employee_count: int = 0
    former_employee_count: int = 0


class PositionOut(BaseModel):
    id: str
    company_id: str
    company_slug: str
    slug: str
    title: str
    department: str
    required_experience: str
    technical_skills: list[str]
    responsibilities: str
    interview_process: str
    salary_range: str
    work_arrangement: str
    career_progression: str
    version: int
    status: str
    review_count: int = 0
    aggregate_rating: AggregateRatingOut
    updated_at: datetime


class PositionRevisionOut(BaseModel):
    id: str
    company_id: str
    company_slug: str
    company_name: str
    position_id: str | None = None
    change_type: str
    proposed_data: dict
    change_summary: str
    badge_label: str
    status: str
    moderator_note: str | None = None
    created_at: datetime


# ---------- Referrals ----------
class ReferralCreateRequest(BaseModel):
    position_id: str | None = None
    title: str = Field(..., min_length=4, max_length=160)
    department: str = Field(..., min_length=2, max_length=80)
    location: str = Field(..., min_length=2, max_length=100)
    experience_required: str = Field(..., min_length=1, max_length=60)
    work_arrangement: str = Field(default="Hybrid", max_length=40)
    job_code: str | None = Field(default=None, max_length=60)
    description: str = Field(..., min_length=15, max_length=2500)
    application_instructions: str = Field(..., min_length=10, max_length=1000)
    expires_in_days: int = Field(default=30, ge=1, le=90)


class ReferralOut(BaseModel):
    id: str
    company_id: str
    company_slug: str
    company_name: str
    position_id: str | None = None
    position_title: str | None = None
    title: str
    department: str
    location: str
    experience_required: str
    work_arrangement: str
    job_code: str | None = None
    description: str
    application_instructions: str
    contributor_alias: str
    badge_label: str
    employment_status: str
    status: str
    report_count: int
    is_mine: bool = False
    expires_at: datetime | None = None
    created_at: datetime


# ---------- Reviews ----------
class ReviewCreateRequest(BaseModel):
    position_id: str | None = None
    employment_status: EmploymentStatus = "CURRENT"
    tenure_label: str = Field(default="1-2 years", max_length=40)
    headline: str = Field(..., min_length=5, max_length=160)
    pros: str = Field(..., min_length=10, max_length=2000)
    cons: str = Field(..., min_length=10, max_length=2000)
    advice: str | None = Field(default=None, max_length=1000)

    technical_environment: int = Field(..., ge=1, le=5)
    actual_responsibilities: int = Field(..., ge=1, le=5)
    work_life_balance: int = Field(..., ge=1, le=5)
    salary_benefits: int = Field(..., ge=1, le=5)
    management: int = Field(..., ge=1, le=5)
    learning_opportunities: int = Field(..., ge=1, le=5)
    career_growth: int = Field(..., ge=1, le=5)
    work_pressure: int = Field(..., ge=1, le=5)


class ReviewOut(BaseModel):
    """Strictly anonymous public review payload — NO user ID, email, or alias."""
    id: str
    company_id: str
    company_slug: str
    position_id: str | None = None
    position_title: str | None = None
    employment_status: str
    tenure_label: str
    headline: str
    pros: str
    cons: str
    advice: str | None = None
    technical_environment: int
    actual_responsibilities: int
    work_life_balance: int
    salary_benefits: int
    management: int
    learning_opportunities: int
    career_growth: int
    work_pressure: int
    overall_rating: float
    badge_label: str
    status: str
    created_at: datetime


class CompanyReviewsResponse(BaseModel):
    aggregate: AggregateRatingOut
    reviews: list[ReviewOut]


# ---------- Discussions ----------
class DiscussionCreateRequest(BaseModel):
    position_id: str | None = None
    category: DiscussionCategory = "DISCUSSION"
    title: str = Field(..., min_length=5, max_length=180)
    body: str = Field(..., min_length=10, max_length=4000)
    salary_amount_text: str | None = Field(default=None, max_length=100)
    interview_outcome: str | None = Field(default=None, max_length=40)


class CommentCreateRequest(BaseModel):
    body: str = Field(..., min_length=2, max_length=1500)


class VoteRequest(BaseModel):
    value: Literal[-1, 1]


class DiscussionCommentOut(BaseModel):
    id: str
    contributor_alias: str
    badge_label: str
    employment_status: str
    body: str
    created_at: datetime


class DiscussionOut(BaseModel):
    id: str
    company_id: str
    company_slug: str
    company_name: str = ""
    position_id: str | None = None
    position_title: str | None = None
    category: str
    title: str
    body: str
    salary_amount_text: str | None = None
    interview_outcome: str | None = None
    contributor_alias: str
    badge_label: str
    employment_status: str
    score: int
    user_vote: int = 0
    comment_count: int = 0
    comments: list[DiscussionCommentOut] = []
    status: str
    created_at: datetime


# ---------- Interview experiences ----------
Difficulty = Literal["EASY", "MEDIUM", "HARD"]
InterviewOutcome = Literal["OFFER", "REJECTED", "PENDING", "WITHDREW"]


class InterviewCreateRequest(BaseModel):
    position_id: str | None = None
    position_title: str = Field(..., min_length=2, max_length=120)
    experience_level: str = Field(..., min_length=1, max_length=60)
    interview_period: str = Field(..., min_length=3, max_length=40)
    rounds_count: int = Field(..., ge=1, le=10)
    difficulty: Difficulty
    outcome: InterviewOutcome | None = None
    topics: list[str] = Field(default_factory=list, max_length=12)
    questions_asked: list[str] = Field(default_factory=list, max_length=20)
    technical_summary: str = Field(..., min_length=20, max_length=3000)
    hr_experience: str | None = Field(default=None, max_length=1500)

    @field_validator("topics", "questions_asked")
    @classmethod
    def clean_list(cls, v: list[str]) -> list[str]:
        out = [x.strip() for x in v if x and x.strip()]
        if any(len(x) > 300 for x in out):
            raise ValueError("Each entry must be at most 300 characters.")
        return out


class InterviewOut(BaseModel):
    id: str
    company_id: str
    company_slug: str
    company_name: str
    company_monogram: str
    company_color: str
    position_id: str | None = None
    position_title: str
    experience_level: str
    interview_period: str
    rounds_count: int
    difficulty: str
    outcome: str | None = None
    topics: list[str]
    questions_asked: list[str]
    technical_summary: str
    hr_experience: str | None = None
    contributor_alias: str
    badge_label: str
    employment_status: str
    status: str
    created_at: datetime


# ---------- Reports, Appeals & Moderation ----------
class ReportCreateRequest(BaseModel):
    target_type: ReportTargetType
    target_id: str
    reason: ReportReason
    details: str = Field(default="", max_length=1000)


class ReportOut(BaseModel):
    id: str
    company_id: str | None = None
    target_type: str
    target_id: str
    reason: str
    details: str
    status: str
    resolution_note: str | None = None
    created_at: datetime


class AppealCreateRequest(BaseModel):
    appeal_type: AppealType
    target_id: str
    reason: str = Field(..., min_length=10, max_length=1500)


class AppealOut(BaseModel):
    id: str
    user_alias: str
    appeal_type: str
    target_id: str
    reason: str
    status: str
    moderator_note: str | None = None
    created_at: datetime


class ModerationDecisionRequest(BaseModel):
    decision: Literal["APPROVE", "REJECT", "RESOLVE", "DISMISS"]
    note: str = Field(default="", max_length=1000)


class RevokeMembershipRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=500)


class AuditLogOut(BaseModel):
    id: str
    actor_alias: str | None = None
    action: str
    target_type: str
    target_id: str
    metadata: dict
    created_at: datetime


class AdminMembershipOut(BaseModel):
    id: str
    user_id: str
    user_alias: str
    company_slug: str
    company_name: str
    badge_label: str
    employment_status: str
    status: str
    verification_method: str
    verified_at: datetime | None = None
    expires_at: datetime | None = None
    revoked_reason: str | None = None



# ---------- Community context ----------
class ContributorOut(BaseModel):
    """Public pseudonymous contributor card — alias + badge only, never email or real identity."""
    contributor_alias: str
    badge_label: str
    employment_status: str
    verified_at: datetime | None = None
    contribution_count: int = 0


class ViewerContextOut(BaseModel):
    authenticated: bool
    membership: MembershipSummary | None = None
    permissions: list[str] = []
    is_moderator: bool = False


class VerificationReviewDecision(BaseModel):
    decision: Literal["APPROVE", "REJECT"]
    note: str = Field(default="", max_length=1000)


class CompanyCreateRequest(BaseModel):
    slug: str = Field(..., min_length=2, max_length=80, pattern=r"^[a-z0-9-]+$")
    name: str = Field(..., min_length=2, max_length=120)
    short_name: str = Field(..., min_length=2, max_length=40)
    industry: str = Field(..., min_length=2, max_length=80)
    headquarters: str = Field(..., min_length=2, max_length=120)
    website: str = Field(default="", max_length=200)
    overview: str = Field(..., min_length=10, max_length=4000)
    employee_count_band: str = Field(default="10,000+", max_length=40)
    brand_color: str = Field(default="#2563EB", pattern=r"^#[0-9A-Fa-f]{6}$")
    logo_monogram: str = Field(default="RL", min_length=1, max_length=6)
    parent_company_slug: str | None = None
    relationship_type: Literal["INDEPENDENT", "PARENT", "SUBSIDIARY", "ACQUIRED"] = "INDEPENDENT"
    relationship_note: str | None = Field(default=None, max_length=1000)


class DomainCreateRequest(BaseModel):
    domain: str = Field(..., min_length=3, max_length=120, pattern=r"^[a-z0-9.-]+\.[a-z]{2,}$")
    is_primary: bool = False
    is_shared: bool = False
    is_ambiguous: bool = False
    requires_manual_review: bool = False
    status: Literal["ACTIVE", "LEGACY", "SUSPENDED"] = "ACTIVE"
    notes: str | None = Field(default=None, max_length=500)


class ModerationSummaryOut(BaseModel):
    pending_verifications: int
    pending_revisions: int
    open_reports: int
    pending_appeals: int


CompanyCardOut.model_rebuild()
CompanyDetailOut.model_rebuild()
