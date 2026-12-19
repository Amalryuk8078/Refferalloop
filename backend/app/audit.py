"""Audit logging and immutable verification history helpers."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog, VerificationHistory


def log_audit(
    db: Session,
    action: str,
    target_type: str,
    target_id: str,
    actor_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        metadata_json=json.dumps(metadata or {}, default=str),
    )
    db.add(entry)
    return entry


def log_verification_event(
    db: Session,
    user_id: str,
    company_id: str,
    event_type: str,
    detail: str,
    membership_id: str | None = None,
    verification_request_id: str | None = None,
    actor_id: str | None = None,
) -> VerificationHistory:
    entry = VerificationHistory(
        user_id=user_id,
        company_id=company_id,
        membership_id=membership_id,
        verification_request_id=verification_request_id,
        event_type=event_type,
        detail=detail,
        actor_id=actor_id,
    )
    db.add(entry)
    return entry
