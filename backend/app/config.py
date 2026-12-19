"""Core application configuration for ReferLoop."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
# Load backend/.env (real environment variables take precedence)
load_dotenv(BASE_DIR / ".env", override=False)


@dataclass(frozen=True)
class Settings:
    app_name: str = "ReferLoop — Company Verified Contributor System"
    database_url: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(BASE_DIR / 'referloop.db').as_posix()}",
    )
    secret_key: str = os.getenv("SECRET_KEY", "dev-referloop-change-me-in-production-9c41f7")
    otp_expiry_minutes: int = int(os.getenv("OTP_EXPIRY_MINUTES", "10"))
    otp_max_attempts: int = int(os.getenv("OTP_MAX_ATTEMPTS", "5"))
    membership_expiry_days: int = int(os.getenv("MEMBERSHIP_EXPIRY_DAYS", "180"))
    session_expiry_hours: int = int(os.getenv("SESSION_EXPIRY_HOURS", "168"))
    min_reviews_for_aggregate: int = int(os.getenv("MIN_REVIEWS_FOR_AGGREGATE", "3"))
    auto_flag_report_threshold: int = int(os.getenv("AUTO_FLAG_REPORT_THRESHOLD", "3"))
    expose_dev_otp: bool = os.getenv("EXPOSE_DEV_OTP", "true").lower() == "true"
    cors_origins: tuple[str, ...] = tuple(
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:3000",
        ).split(",")
        if origin.strip()
    )


settings = Settings()
