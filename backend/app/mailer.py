"""OTP delivery. Uses SMTP when SMTP_HOST is configured, otherwise logs to the console (dev).

The raw work email is only held in memory for the duration of the request; it is
never persisted (only a keyed hash and a masked form are stored).
"""

from __future__ import annotations

import logging
import os
import smtplib
from email.message import EmailMessage

logger = logging.getLogger("referloop.mailer")


def send_otp_email(to_address: str, otp: str, company_name: str, expiry_minutes: int) -> None:
    host = os.getenv("SMTP_HOST")
    subject = f"Your ReferLoop {company_name} verification code"
    body = (
        f"Your ReferLoop verification code is {otp}.\n\n"
        f"It expires in {expiry_minutes} minutes. If you did not request this, ignore this email.\n"
        "ReferLoop never shows your work email to other community members."
    )
    if not host:
        logger.warning("[DEV MAILER] OTP for %s verification: %s", company_name, otp)
        return
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = os.getenv("SMTP_FROM", "no-reply@referloop.local")
    msg["To"] = to_address
    msg.set_content(body)
    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=10) as smtp:
        if os.getenv("SMTP_STARTTLS", "true").lower() == "true":
            smtp.starttls()
        user = os.getenv("SMTP_USER")
        if user:
            smtp.login(user, os.getenv("SMTP_PASSWORD", ""))
        smtp.send_message(msg)


def deliver_otp_in_background(
    to_address: str,
    otp: str,
    company_name: str,
    expiry_minutes: int,
    *,
    user_id: str,
    company_id: str,
    verification_request_id: str,
    attempts: int = 3,
    backoff_seconds: float = 2.0,
) -> None:
    """Background-task entry point: send the OTP with retries; never raises.

    Runs after the HTTP response has been returned, so SMTP latency or outages
    never block or fail the verification request itself. On final failure a
    verification-history event is written so the user can see what happened and
    request a new code.
    """
    import time

    from app.security import mask_email_internal

    masked = mask_email_internal(to_address)
    for attempt in range(1, attempts + 1):
        try:
            send_otp_email(to_address, otp, company_name, expiry_minutes)
            logger.info("OTP email delivered to %s (attempt %d)", masked, attempt)
            return
        except Exception as exc:  # noqa: BLE001 - background task must not crash the worker
            logger.warning("OTP email to %s failed (attempt %d/%d): %s", masked, attempt, attempts, exc)
            if attempt < attempts:
                time.sleep(backoff_seconds * attempt)

    try:
        from app.audit import log_verification_event
        from app.database import SessionLocal

        with SessionLocal() as db:
            log_verification_event(
                db,
                user_id=user_id,
                company_id=company_id,
                verification_request_id=verification_request_id,
                event_type="OTP_DELIVERY_FAILED",
                detail=f"We could not deliver the verification code to {masked}. Please request a new code.",
            )
            db.commit()
    except Exception:  # noqa: BLE001
        logger.exception("Failed to record OTP delivery failure for request %s", verification_request_id)
