"""Employee email verification, OTP lifecycle, re-verification, history & revocation routes."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import log_audit, log_verification_event
from app.config import settings
from app.database import get_db
from app.mailer import deliver_otp_in_background
from app.deps import check_and_record_rate_limit, ensure_utc, get_company_by_slug, get_current_user
from app.models import (
    Company,
    CompanyMembership,
    OtpToken,
    User,
    VerificationHistory,
    VerificationRequest,
)
from app.schemas import (
    MembershipSummary,
    VerificationConfirmRequest,
    VerificationHistoryOut,
    VerificationInitiateRequest,
    VerificationInitiateResponse,
)
from app.security import (
    extract_domain,
    generate_otp,
    hash_email,
    hash_otp,
    mask_email_internal,
    verify_otp_hash,
)
from app.services import (
    evaluate_domain_for_company,
    issue_verified_membership,
    make_badge_label,
    serialize_membership,
)

router = APIRouter(prefix="/api/verifications", tags=["Verification"])


@router.post("/initiate", response_model=VerificationInitiateResponse)
def initiate_verification(
    payload: VerificationInitiateRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    company = get_company_by_slug(db, payload.company_slug)

    # Rate limit: 3 OTP/verification attempts per 15 min per user+company
    check_and_record_rate_limit(
        db,
        bucket_key=f"verify_init:{user.id}:{company.id}",
        limit=3,
        window_seconds=900,
        error_message="Too many verification requests for this company. Please wait 15 minutes.",
    )

    # Prevent same work email from actively verifying two different users at the same company
    work_email_h = hash_email(payload.work_email)
    existing_other = db.scalar(
        select(CompanyMembership).where(
            CompanyMembership.company_id == company.id,
            CompanyMembership.work_email_hash == work_email_h,
            CompanyMembership.user_id != user.id,
            CompanyMembership.status == "VERIFIED",
        )
    )
    if existing_other:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This official email is already linked to another active verified membership.",
        )

    current = db.scalar(
        select(CompanyMembership).where(
            CompanyMembership.user_id == user.id,
            CompanyMembership.company_id == company.id,
        )
    )
    if current and current.status == "REVOKED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Your {company.short_name} verification was revoked. Submit an appeal instead of re-verifying.",
        )

    domain = extract_domain(payload.work_email)
    _dom_rec, needs_manual, ambiguity_flag, reason = evaluate_domain_for_company(db, company, domain)

    # Inbox access proves only that the user controls the address today. A
    # FORMER-employment claim cannot be proven by OTP, so it goes to manual review.
    if payload.employment_status == "FORMER" and not needs_manual:
        needs_manual = True
        reason = (
            f"Former-employee claims for {company.short_name} require manual review with supporting evidence."
        )
    if needs_manual and not (payload.evidence_note or "").strip():
        raise HTTPException(
            status_code=422,
            detail=(reason or "Manual review required.")
            + " Please add an evidence note (e.g. team, joining year, offer/relieving letter reference).",
        )

    method = "MANUAL" if needs_manual else "EMAIL_OTP"
    initial_status = "PENDING_MANUAL_REVIEW" if needs_manual else "OTP_SENT"

    req = VerificationRequest(
        user_id=user.id,
        company_id=company.id,
        work_email_hash=work_email_h,
        work_email_masked=mask_email_internal(payload.work_email),
        domain=domain,
        employment_status=payload.employment_status,
        method=method,
        status=initial_status,
        ambiguity_flag=ambiguity_flag,
        ambiguity_reason=reason,
        evidence_note=(payload.evidence_note or "").strip() or None,
    )
    db.add(req)
    db.flush()

    membership = db.scalar(
        select(CompanyMembership).where(
            CompanyMembership.user_id == user.id,
            CompanyMembership.company_id == company.id,
        )
    )
    if not membership:
        membership = CompanyMembership(
            user_id=user.id,
            company_id=company.id,
            badge_label=make_badge_label(company, payload.employment_status),
            employment_status=payload.employment_status,
            status="PENDING",
            verification_method=method,
            active_verification_request_id=req.id,
        )
        db.add(membership)
        db.flush()

    dev_otp = None
    expires_at = None
    if method == "EMAIL_OTP":
        otp = generate_otp()
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.otp_expiry_minutes)
        token = OtpToken(
            verification_request_id=req.id,
            otp_hash=hash_otp(otp, req.id),
            expires_at=expires_at,
            max_attempts=settings.otp_max_attempts,
        )
        db.add(token)
        dev_otp = otp if settings.expose_dev_otp else None
        event_type = "OTP_REQUESTED"
        detail = f"Verification OTP sent to approved {company.short_name} domain ({domain})."
        msg = (
            f"A 6-digit verification code has been issued for your {company.short_name} email. "
            f"It expires in {settings.otp_expiry_minutes} minutes."
        )
    else:
        event_type = "MANUAL_SUBMITTED"
        detail = reason or f"Manual verification queued for {company.short_name} ({domain})."
        msg = reason or "Your verification request has been submitted for manual moderator review."

    log_verification_event(
        db,
        user_id=user.id,
        company_id=company.id,
        membership_id=membership.id,
        verification_request_id=req.id,
        event_type=event_type,
        detail=detail,
        actor_id=user.id,
    )
    log_audit(
        db,
        action=event_type,
        target_type="VERIFICATION_REQUEST",
        target_id=req.id,
        actor_id=user.id,
        metadata={"company_slug": company.slug, "domain": domain, "method": method, "ambiguity": ambiguity_flag},
    )
    db.commit()

    # Deliver the code after the response is sent (and only once the request is persisted).
    if method == "EMAIL_OTP":
        background_tasks.add_task(
            deliver_otp_in_background,
            payload.work_email,
            otp,
            company.name,
            settings.otp_expiry_minutes,
            user_id=user.id,
            company_id=company.id,
            verification_request_id=req.id,
        )

    return VerificationInitiateResponse(
        request_id=req.id,
        company_slug=company.slug,
        company_name=company.name,
        domain=domain,
        method=method,
        status=initial_status,
        ambiguity_flag=ambiguity_flag,
        ambiguity_reason=reason,
        expires_at=expires_at,
        message=msg,
        dev_otp_preview=dev_otp,
    )


@router.post("/confirm", response_model=MembershipSummary)
def confirm_otp(
    payload: VerificationConfirmRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = db.get(VerificationRequest, payload.request_id)
    if not req or req.user_id != user.id:
        raise HTTPException(status_code=404, detail="Verification request not found.")
    if req.method != "EMAIL_OTP":
        raise HTTPException(status_code=400, detail="This request requires manual moderator verification.")
    if req.status != "OTP_SENT":
        raise HTTPException(status_code=400, detail=f"This verification request is already {req.status}.")

    otp_token = db.scalar(
        select(OtpToken)
        .where(OtpToken.verification_request_id == req.id, OtpToken.consumed_at.is_(None))
        .order_by(OtpToken.created_at.desc())
    )
    if not otp_token:
        raise HTTPException(status_code=400, detail="No active OTP found for this request.")

    now = datetime.now(timezone.utc)
    if ensure_utc(otp_token.expires_at) < now:
        req.status = "EXPIRED"
        db.commit()
        raise HTTPException(status_code=400, detail="Verification code has expired. Please request a new OTP.")

    if otp_token.attempts >= otp_token.max_attempts:
        req.status = "EXPIRED"
        db.commit()
        raise HTTPException(status_code=429, detail="Maximum OTP attempts exceeded. Please request a new code.")

    if not verify_otp_hash(payload.otp_code, req.id, otp_token.otp_hash):
        otp_token.attempts += 1
        remaining = max(otp_token.max_attempts - otp_token.attempts, 0)
        db.commit()
        raise HTTPException(
            status_code=400,
            detail=f"Invalid verification code. {remaining} attempt(s) remaining.",
        )

    company = db.get(Company, req.company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Company no longer exists.")

    otp_token.consumed_at = now
    membership, _ = issue_verified_membership(db, company, req, "EMAIL_OTP", actor_id=user.id)
    db.commit()
    db.refresh(membership)

    return serialize_membership(membership, company)


@router.get("/memberships", response_model=list[MembershipSummary])
def my_memberships(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    memberships = list(
        db.scalars(
            select(CompanyMembership)
            .where(CompanyMembership.user_id == user.id)
            .order_by(CompanyMembership.updated_at.desc())
        ).all()
    )
    out = []
    for m in memberships:
        co = db.get(Company, m.company_id)
        if co:
            out.append(serialize_membership(m, co))
    return out


@router.get("/history", response_model=list[VerificationHistoryOut])
def my_verification_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = list(
        db.scalars(
            select(VerificationHistory)
            .where(VerificationHistory.user_id == user.id)
            .order_by(VerificationHistory.created_at.desc())
            .limit(100)
        ).all()
    )
    out = []
    for r in rows:
        co = db.get(Company, r.company_id)
        out.append(
            VerificationHistoryOut(
                id=r.id,
                company_id=r.company_id,
                company_slug=co.slug if co else "",
                company_name=co.name if co else "Unknown",
                event_type=r.event_type,
                detail=r.detail,
                created_at=ensure_utc(r.created_at),
            )
        )
    return out
