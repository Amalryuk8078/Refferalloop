"""Moderator & admin tooling: manual verification, position revisions, reports, appeals,
revocation, audit trail and company directory administration."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit import log_audit, log_verification_event
from app.database import get_db
from app.deps import ensure_utc, get_company_by_slug, require_moderator
from app.models import (
    Appeal,
    AuditLog,
    Company,
    CompanyDomain,
    CompanyMembership,
    Position,
    PositionRevision,
    Report,
    User,
    VerificationRequest,
)
from app.routers.positions import serialize_revision
from app.routers.safety import serialize_appeal, serialize_report
from app.schemas import (
    AdminMembershipOut,
    AppealOut,
    AuditLogOut,
    CompanyCreateRequest,
    CompanyDomainOut,
    DomainCreateRequest,
    ModerationDecisionRequest,
    ModerationSummaryOut,
    PositionRevisionOut,
    ReportOut,
    RevokeMembershipRequest,
    VerificationRequestOut,
    VerificationReviewDecision,
)
from app.services import (
    CONTENT_MODELS,
    REMOVED_STATUS,
    VISIBLE_STATUS,
    issue_verified_membership,
    sweep_expired_memberships,
)

router = APIRouter(prefix="/api/moderation", tags=["Moderation"])

POSITION_FIELDS = (
    "title", "department", "required_experience", "responsibilities", "interview_process",
    "salary_range", "work_arrangement", "career_progression",
)


def require_admin(user: User = Depends(require_moderator)) -> User:
    if user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Admin permissions required.")
    return user


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:110] or "position"


# ---------------------------------------------------------------- summary
@router.get("/summary", response_model=ModerationSummaryOut)
def summary(_: User = Depends(require_moderator), db: Session = Depends(get_db)):
    def count(model, *conds):
        return db.scalar(select(func.count(model.id)).where(*conds)) or 0

    return ModerationSummaryOut(
        pending_verifications=count(VerificationRequest, VerificationRequest.status == "PENDING_MANUAL_REVIEW"),
        pending_revisions=count(PositionRevision, PositionRevision.status == "PENDING"),
        open_reports=count(Report, Report.status == "OPEN"),
        pending_appeals=count(Appeal, Appeal.status == "PENDING"),
    )


# ---------------------------------------------------------------- manual verification
def _serialize_vreq(db: Session, r: VerificationRequest) -> VerificationRequestOut:
    u = db.get(User, r.user_id)
    c = db.get(Company, r.company_id)
    return VerificationRequestOut(
        id=r.id,
        user_alias=u.public_alias if u else "Unknown",
        company_id=r.company_id,
        company_slug=c.slug if c else "",
        company_name=c.name if c else "",
        work_email_masked=r.work_email_masked,
        domain=r.domain,
        employment_status=r.employment_status,
        method=r.method,
        status=r.status,
        ambiguity_flag=r.ambiguity_flag,
        ambiguity_reason=r.ambiguity_reason,
        evidence_note=r.evidence_note,
        reviewer_note=r.reviewer_note,
        created_at=ensure_utc(r.created_at),
        completed_at=ensure_utc(r.completed_at),
    )


@router.get("/verification-requests", response_model=list[VerificationRequestOut])
def list_verification_requests(
    status_filter: str = "PENDING_MANUAL_REVIEW",
    _: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(VerificationRequest)
        .where(VerificationRequest.status == status_filter)
        .order_by(VerificationRequest.created_at.asc())
        .limit(200)
    ).all()
    return [_serialize_vreq(db, r) for r in rows]


@router.post("/verification-requests/{request_id}/decision", response_model=VerificationRequestOut)
def decide_verification(
    request_id: str,
    payload: VerificationReviewDecision,
    moderator: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    req = db.get(VerificationRequest, request_id)
    if not req or req.status != "PENDING_MANUAL_REVIEW":
        raise HTTPException(status_code=404, detail="No pending manual verification with this id.")
    if req.user_id == moderator.id:
        raise HTTPException(status_code=403, detail="Moderators cannot review their own verification.")
    company = db.get(Company, req.company_id)
    req.reviewer_note = payload.note.strip() or None
    req.reviewed_by_id = moderator.id

    if payload.decision == "APPROVE":
        issue_verified_membership(db, company, req, "MANUAL", actor_id=moderator.id)
    else:
        req.status = "REJECTED"
        req.completed_at = datetime.now(timezone.utc)
        m = db.scalar(
            select(CompanyMembership).where(
                CompanyMembership.user_id == req.user_id, CompanyMembership.company_id == company.id
            )
        )
        log_verification_event(
            db, user_id=req.user_id, company_id=company.id, membership_id=m.id if m else None,
            verification_request_id=req.id, event_type="MANUAL_REJECTED",
            detail=payload.note.strip() or "Manual verification was not approved.", actor_id=moderator.id,
        )
        log_audit(db, "MANUAL_REJECTED", "VERIFICATION_REQUEST", req.id, actor_id=moderator.id)
    db.commit()
    return _serialize_vreq(db, req)


# ---------------------------------------------------------------- position revisions
@router.get("/position-revisions", response_model=list[PositionRevisionOut])
def list_revisions(_: User = Depends(require_moderator), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(PositionRevision).where(PositionRevision.status == "PENDING").order_by(PositionRevision.created_at)
    ).all()
    return [serialize_revision(db, r) for r in rows]


@router.post("/position-revisions/{revision_id}/decision", response_model=PositionRevisionOut)
def decide_revision(
    revision_id: str,
    payload: ModerationDecisionRequest,
    moderator: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    rev = db.get(PositionRevision, revision_id)
    if not rev or rev.status != "PENDING":
        raise HTTPException(status_code=404, detail="No pending revision with this id.")
    if payload.decision not in {"APPROVE", "REJECT"}:
        raise HTTPException(status_code=422, detail="Decision must be APPROVE or REJECT.")
    author = db.get(CompanyMembership, rev.membership_id)
    if author and author.user_id == moderator.id:
        raise HTTPException(status_code=403, detail="Moderators cannot approve their own suggestions.")

    now = datetime.now(timezone.utc)
    if payload.decision == "APPROVE":
        data = json.loads(rev.proposed_data)
        if rev.change_type == "CREATE":
            base = _slugify(data["title"])
            slug, n = base, 2
            while db.scalar(select(Position.id).where(Position.company_id == rev.company_id, Position.slug == slug)):
                slug, n = f"{base}-{n}", n + 1
            position = Position(
                company_id=rev.company_id,
                slug=slug,
                technical_skills=json.dumps(data.get("technical_skills", [])),
                created_by_membership_id=rev.membership_id,
                version=1,
                **{f: data[f] for f in POSITION_FIELDS},
            )
            db.add(position)
            db.flush()
            rev.position_id = position.id
        else:
            position = db.get(Position, rev.position_id)
            if not position:
                raise HTTPException(status_code=404, detail="Target position no longer exists.")
            for f in POSITION_FIELDS:
                setattr(position, f, data[f])
            position.technical_skills = json.dumps(data.get("technical_skills", []))
            position.version += 1
        rev.status = "APPROVED"
    else:
        rev.status = "REJECTED"
    rev.moderator_note = payload.note.strip() or None
    rev.reviewed_by_id = moderator.id
    rev.reviewed_at = now
    log_audit(db, f"POSITION_REVISION_{rev.status}", "POSITION_REVISION", rev.id, actor_id=moderator.id,
              metadata={"position_id": rev.position_id, "change_type": rev.change_type})
    db.commit()
    return serialize_revision(db, rev)


# ---------------------------------------------------------------- reports
@router.get("/reports", response_model=list[ReportOut])
def list_reports(_: User = Depends(require_moderator), db: Session = Depends(get_db)):
    rows = db.scalars(select(Report).where(Report.status == "OPEN").order_by(Report.created_at)).all()
    return [serialize_report(r) for r in rows]


@router.post("/reports/{report_id}/decision", response_model=ReportOut)
def decide_report(
    report_id: str,
    payload: ModerationDecisionRequest,
    moderator: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    """RESOLVE = report upheld, content removed. DISMISS = report rejected; content restored
    if no other open reports remain."""
    report = db.get(Report, report_id)
    if not report or report.status != "OPEN":
        raise HTTPException(status_code=404, detail="No open report with this id.")
    if payload.decision not in {"RESOLVE", "DISMISS"}:
        raise HTTPException(status_code=422, detail="Decision must be RESOLVE or DISMISS.")
    target = db.get(CONTENT_MODELS[report.target_type], report.target_id)
    now = datetime.now(timezone.utc)

    if payload.decision == "RESOLVE":
        report.status = "RESOLVED"
        # Close every open report on the same target
        for other in db.scalars(
            select(Report).where(
                Report.target_type == report.target_type, Report.target_id == report.target_id,
                Report.status == "OPEN", Report.id != report.id,
            )
        ).all():
            other.status, other.resolved_by_id, other.resolved_at = "RESOLVED", moderator.id, now
        if target:
            target.status = REMOVED_STATUS[report.target_type]
    else:
        report.status = "DISMISSED"
        db.flush()
        remaining = db.scalar(
            select(func.count(Report.id)).where(
                Report.target_type == report.target_type, Report.target_id == report.target_id,
                Report.status == "OPEN",
            )
        ) or 0
        if target and target.status == "FLAGGED" and remaining == 0:
            target.status = VISIBLE_STATUS[report.target_type]
    report.resolution_note = payload.note.strip() or None
    report.resolved_by_id = moderator.id
    report.resolved_at = now
    log_audit(db, f"REPORT_{report.status}", report.target_type, report.target_id, actor_id=moderator.id,
              metadata={"report_id": report.id})
    db.commit()
    return serialize_report(report)


# ---------------------------------------------------------------- appeals
@router.get("/appeals", response_model=list[AppealOut])
def list_appeals(_: User = Depends(require_moderator), db: Session = Depends(get_db)):
    rows = db.scalars(select(Appeal).where(Appeal.status == "PENDING").order_by(Appeal.created_at)).all()
    return [serialize_appeal(db, a) for a in rows]


@router.post("/appeals/{appeal_id}/decision", response_model=AppealOut)
def decide_appeal(
    appeal_id: str,
    payload: ModerationDecisionRequest,
    moderator: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    appeal = db.get(Appeal, appeal_id)
    if not appeal or appeal.status != "PENDING":
        raise HTTPException(status_code=404, detail="No pending appeal with this id.")
    if appeal.user_id == moderator.id:
        raise HTTPException(status_code=403, detail="Moderators cannot decide their own appeals.")
    if payload.decision not in {"APPROVE", "REJECT"}:
        raise HTTPException(status_code=422, detail="Decision must be APPROVE or REJECT.")
    now = datetime.now(timezone.utc)

    if payload.decision == "APPROVE":
        if appeal.appeal_type == "VERIFICATION_REVOCATION":
            m = db.get(CompanyMembership, appeal.target_id)
            if m and m.status == "REVOKED":
                exp = ensure_utc(m.expires_at)
                m.status = "VERIFIED" if exp and exp > now else "EXPIRED"
                m.revoked_at, m.revoked_reason = None, None
                log_verification_event(
                    db, user_id=m.user_id, company_id=m.company_id, membership_id=m.id,
                    event_type="REINSTATED", detail="Revocation overturned on appeal.", actor_id=moderator.id,
                )
        else:
            for ttype, model in CONTENT_MODELS.items():
                t = db.get(model, appeal.target_id)
                if t:
                    t.status, t.report_count = VISIBLE_STATUS[ttype], 0
                    break
        appeal.status = "APPROVED"
    else:
        appeal.status = "REJECTED"
    appeal.moderator_note = payload.note.strip() or None
    appeal.resolved_by_id = moderator.id
    appeal.resolved_at = now
    log_audit(db, f"APPEAL_{appeal.status}", "APPEAL", appeal.id, actor_id=moderator.id)
    db.commit()
    return serialize_appeal(db, appeal)


# ---------------------------------------------------------------- memberships & revocation
def _serialize_admin_membership(db: Session, m: CompanyMembership) -> AdminMembershipOut:
    u = db.get(User, m.user_id)
    c = db.get(Company, m.company_id)
    return AdminMembershipOut(
        id=m.id, user_id=m.user_id, user_alias=u.public_alias if u else "Unknown",
        company_slug=c.slug if c else "", company_name=c.name if c else "",
        badge_label=m.badge_label, employment_status=m.employment_status, status=m.status,
        verification_method=m.verification_method, verified_at=ensure_utc(m.verified_at),
        expires_at=ensure_utc(m.expires_at), revoked_reason=m.revoked_reason,
    )


@router.get("/memberships", response_model=list[AdminMembershipOut])
def list_memberships(
    company_slug: str | None = None,
    _: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    stmt = select(CompanyMembership).order_by(CompanyMembership.updated_at.desc()).limit(300)
    if company_slug:
        stmt = stmt.where(CompanyMembership.company_id == get_company_by_slug(db, company_slug).id)
    return [_serialize_admin_membership(db, m) for m in db.scalars(stmt).all()]


@router.post("/memberships/{membership_id}/revoke", response_model=AdminMembershipOut)
def revoke_membership(
    membership_id: str,
    payload: RevokeMembershipRequest,
    moderator: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    m = db.get(CompanyMembership, membership_id)
    if not m:
        raise HTTPException(status_code=404, detail="Membership not found.")
    if m.status == "REVOKED":
        raise HTTPException(status_code=400, detail="Membership is already revoked.")
    m.status = "REVOKED"
    m.revoked_at = datetime.now(timezone.utc)
    m.revoked_reason = payload.reason.strip()
    log_verification_event(
        db, user_id=m.user_id, company_id=m.company_id, membership_id=m.id,
        event_type="REVOKED", detail=f"Verification revoked: {m.revoked_reason}", actor_id=moderator.id,
    )
    log_audit(db, "MEMBERSHIP_REVOKED", "COMPANY_MEMBERSHIP", m.id, actor_id=moderator.id,
              metadata={"reason": m.revoked_reason})
    db.commit()
    return _serialize_admin_membership(db, m)


@router.post("/maintenance/expire-memberships")
def expire_memberships(_: User = Depends(require_moderator), db: Session = Depends(get_db)):
    return {"expired": sweep_expired_memberships(db)}


# ---------------------------------------------------------------- audit trail
@router.get("/audit-logs", response_model=list[AuditLogOut])
def audit_logs(limit: int = 100, _: User = Depends(require_moderator), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 500))).all()
    out = []
    for a in rows:
        actor = db.get(User, a.actor_id) if a.actor_id else None
        out.append(AuditLogOut(
            id=a.id, actor_alias=actor.public_alias if actor else None, action=a.action,
            target_type=a.target_type, target_id=a.target_id,
            metadata=json.loads(a.metadata_json or "{}"), created_at=ensure_utc(a.created_at),
        ))
    return out


# ---------------------------------------------------------------- company directory admin
@router.post("/companies", status_code=status.HTTP_201_CREATED)
def create_company(payload: CompanyCreateRequest, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.scalar(select(Company.id).where((Company.slug == payload.slug) | (Company.name == payload.name))):
        raise HTTPException(status_code=409, detail="A company with this slug or name already exists.")
    parent_id = None
    if payload.parent_company_slug:
        parent_id = get_company_by_slug(db, payload.parent_company_slug).id
    company = Company(**payload.model_dump(exclude={"parent_company_slug"}), parent_company_id=parent_id)
    db.add(company)
    db.flush()
    log_audit(db, "COMPANY_CREATED", "COMPANY", company.id, actor_id=admin.id, metadata={"slug": company.slug})
    db.commit()
    return {"id": company.id, "slug": company.slug}


@router.post("/companies/{slug}/domains", response_model=CompanyDomainOut, status_code=status.HTTP_201_CREATED)
def add_domain(
    slug: str, payload: DomainCreateRequest, admin: User = Depends(require_admin), db: Session = Depends(get_db)
):
    company = get_company_by_slug(db, slug)
    if db.scalar(select(CompanyDomain.id).where(
        CompanyDomain.company_id == company.id, CompanyDomain.domain == payload.domain
    )):
        raise HTTPException(status_code=409, detail="Domain already registered for this company.")
    d = CompanyDomain(company_id=company.id, **payload.model_dump())
    db.add(d)
    db.flush()
    log_audit(db, "DOMAIN_ADDED", "COMPANY_DOMAIN", d.id, actor_id=admin.id,
              metadata={"company_slug": company.slug, "domain": d.domain})
    db.commit()
    return CompanyDomainOut(
        id=d.id, domain=d.domain, is_primary=d.is_primary, is_shared=d.is_shared,
        is_ambiguous=d.is_ambiguous, requires_manual_review=d.requires_manual_review,
        status=d.status, notes=d.notes,
    )
