"""Cryptographic, hashing, token, and privacy utility helpers."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import time

from app.config import settings


def hash_password(password: str, salt: str | None = None) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with per-user salt."""
    if salt is None:
        salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against its stored PBKDF2-HMAC-SHA256 hash."""
    try:
        algo, salt, expected_hex = stored_hash.split("$", 2)
    except ValueError:
        return False
    if algo != "pbkdf2_sha256":
        return False
    candidate = hash_password(password, salt=salt).split("$", 2)[2]
    return hmac.compare_digest(candidate, expected_hex)


def hash_email(email: str) -> str:
    """Deterministic keyed SHA-256 hash for work email deduplication without storing raw emails."""
    normalized = email.strip().lower()
    return hmac.new(
        settings.secret_key.encode("utf-8"),
        normalized.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def mask_email_internal(email: str) -> str:
    """Mask email for internal audit/history display only (never exposed publicly)."""
    local, _, domain = email.strip().lower().partition("@")
    if not local or not domain:
        return "***"
    prefix = local[0]
    suffix = local[-1] if len(local) > 2 else ""
    return f"{prefix}***{suffix}@{domain}"


def extract_domain(email: str) -> str:
    """Extract normalized lowercase domain from an email address."""
    return email.strip().lower().rsplit("@", 1)[-1]


def generate_otp() -> str:
    """Generate a cryptographically secure 6-digit OTP."""
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(otp: str, request_id: str) -> str:
    """Hash OTP bound to its verification request ID."""
    payload = f"{request_id}:{otp.strip()}".encode("utf-8")
    return hmac.new(settings.secret_key.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def verify_otp_hash(otp: str, request_id: str, stored_hash: str) -> bool:
    """Constant-time OTP hash check."""
    candidate = hash_otp(otp, request_id)
    return hmac.compare_digest(candidate, stored_hash)


def content_fingerprint(*parts: str) -> str:
    """Compute a normalized SHA-256 fingerprint for duplicate content detection."""
    normalized = " | ".join(re.sub(r"\s+", " ", (p or "").strip().lower()) for p in parts)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def generate_public_alias(seed_hint: str | None = None) -> str:
    """Generate an opaque public contributor alias that hides private identity."""
    token = secrets.token_hex(2).upper()
    if seed_hint:
        digest = hashlib.sha256(f"{seed_hint}:{token}".encode("utf-8")).hexdigest()[:4].upper()
        return f"Contributor #{digest}"
    return f"Contributor #{token}"


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def create_access_token(user_id: str, role: str) -> str:
    """Create a signed HMAC-SHA256 bearer token (JWT-compatible compact format)."""
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "RLT"}, separators=(",", ":")).encode())
    exp = int(time.time()) + settings.session_expiry_hours * 3600
    payload = _b64url_encode(
        json.dumps({"sub": user_id, "role": role, "exp": exp}, separators=(",", ":")).encode()
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = _b64url_encode(
        hmac.new(settings.secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    )
    return f"{header}.{payload}.{sig}"


def decode_access_token(token: str) -> dict | None:
    """Validate and decode a signed access token. Returns None if invalid or expired."""
    parts = token.split(".")
    if len(parts) != 3:
        return None
    header, payload, sig = parts
    signing_input = f"{header}.{payload}".encode("ascii")
    expected_sig = _b64url_encode(
        hmac.new(settings.secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    )
    if not hmac.compare_digest(sig, expected_sig):
        return None
    try:
        data = json.loads(_b64url_decode(payload).decode("utf-8"))
    except Exception:
        return None
    if int(data.get("exp", 0)) < int(time.time()):
        return None
    return data
