"""User-facing abuse prevention: content reports and appeals."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import log_audit
from app.config import settings
from app.database import get_db
from app.deps import check_and_record_rate_limit, ensure_utc, get_current_user
from app.models import Appeal, CompanyMembership, Report, User
from app.schemas import AppealCreateRequest, AppealOut, ReportCreateRequest, ReportOut
from app.services import CONTENT_MODELS, VISIBLE_STATUS

router = APIRouter(prefix="/api", tags=["Reports & Appeals"])


def serialize_report(r: Report) -> ReportOut:
    return ReportOut(
        id=r.id,
        company_id=r.company_id,
        target_type=r.target_type,
        target_id=r.target_id,
        reason=r.reason,
        details=r.details,
        status=r.status,
        resolution_note=r.resolution_note,
        created_at=ensure_utc(r.created_at),
    )


def serialize_appeal(db: Session, a: Appeal) -> AppealOut:
    u = db.get(User, a.user_id)
    return AppealOut(
        id=a.id,
        user_alias=u.public_alias if u else "Unknown",
        appeal_type=a.appeal_type,
        target_id=a.target_id,
        reason=a.reason,
        status=a.status,
        moderator_note=a.moderator_note,
        created_at=ensure_utc(a.created_at),
    )


@router.post("/reports", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def create_report(
    payload: ReportCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    model = CONTENT_MODELS[payload.target_type]
    target = db.get(model, payload.target_id)
    if not target:
        raise HTTPException(status_code=404, detail="Reported content not found.")
    if target.user_id == user.id:
        raise HTTPException(status_code=400, detail="You cannot report your own content.")
    if payload.reason == "FAKE_REFERRAL" and payload.target_type != "REFERRAL":
        raise HTTPException(status_code=422, detail="FAKE_REFERRAL can only be used on referrals.")

    already = db.scalar(
        select(Report.id).where(
            Report.reporter_id == user.id,
            Report.target_type == payload.target_type,
            Report.target_id == payload.target_id,
        )
    )
    if already:
        raise HTTPException(status_code=409, detail="You have already reported this content.")

    check_and_record_rate_limit(
        db, f"report_create:{user.id}", limit=20, window_seconds=86400,
        error_message="Report limit reached for today.",
    )

    report = Report(
        reporter_id=user.id,
        company_id=target.company_id,
        target_type=payload.target_type,
        target_id=payload.target_id,
        reason=payload.reason,
        details=payload.details.strip(),
    )
    db.add(report)
    target.report_count = (target.report_count or 0) + 1
    if (
        target.report_count >= settings.auto_flag_report_threshold
        and target.status == VISIBLE_STATUS[payload.target_type]
    ):
        target.status = "FLAGGED"  # hidden from public lists until a moderator decides
        log_audit(db, "CONTENT_AUTO_FLAGGED", payload.target_type, target.id,
                  metadata={"report_count": target.report_count})
    db.flush()
    log_audit(db, "REPORT_FILED", payload.target_type, payload.target_id, actor_id=user.id,
              metadata={"reason": payload.reason})
    db.commit()
    return serialize_report(report)


@router.post("/appeals", response_model=AppealOut, status_code=status.HTTP_201_CREATED)
def create_appeal(
    payload: AppealCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.appeal_type == "VERIFICATION_REVOCATION":
        m = db.get(CompanyMembership, payload.target_id)
        if not m or m.user_id != user.id:
            raise HTTPException(status_code=404, detail="Membership not found.")
        if m.status != "REVOKED":
            raise HTTPException(status_code=400, detail="Only revoked verifications can be appealed.")
    else:
        owned = False
        for model in CONTENT_MODELS.values():
            t = db.get(model, payload.target_id)
            if t and t.user_id == user.id:
                owned = t.status in {"REMOVED", "HIDDEN", "FLAGGED"}
                break
        if not owned:
            raise HTTPException(status_code=400, detail="You can only appeal moderation of your own content.")

    if db.scalar(
        select(Appeal.id).where(
            Appeal.user_id == user.id, Appeal.target_id == payload.target_id, Appeal.status == "PENDING"
        )
    ):
        raise HTTPException(status_code=409, detail="An appeal for this item is already pending.")

    appeal = Appeal(
        user_id=user.id,
        appeal_type=payload.appeal_type,
        target_id=payload.target_id,
        reason=payload.reason.strip(),
    )
    db.add(appeal)
    db.flush()
    log_audit(db, "APPEAL_SUBMITTED", "APPEAL", appeal.id, actor_id=user.id,
              metadata={"appeal_type": payload.appeal_type})
    db.commit()
    return serialize_appeal(db, appeal)


@router.get("/appeals/mine", response_model=list[AppealOut])
def my_appeals(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Appeal).where(Appeal.user_id == user.id).order_by(Appeal.created_at.desc())).all()
    return [serialize_appeal(db, a) for a in rows]
