"""Shared fixtures: isolated temp SQLite DB, migrations + seed run via app lifespan."""

from __future__ import annotations

import os
import sys
import tempfile
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

_TMP = Path(tempfile.mkdtemp(prefix="referloop-test-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ["EXPOSE_DEV_OTP"] = "true"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ.pop("SMTP_HOST", None)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

MOD_EMAIL, DEMO_PASSWORD = "moderator@referloop.dev", "Referloop@123"


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:  # runs alembic upgrade + seed
        yield c


@pytest.fixture(scope="session")
def mod_headers(client):
    r = client.post("/api/auth/login", json={"email": MOD_EMAIL, "password": DEMO_PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def new_user(client):
    """Factory: register a fresh user, return auth headers."""

    def _make():
        email = f"user-{uuid.uuid4().hex[:10]}@personal.test"
        r = client.post("/api/auth/register", json={"email": email, "password": "StrongPass123"})
        assert r.status_code == 201, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    return _make


@pytest.fixture
def verify(client):
    """Factory: OTP-verify headers' user at a company; returns membership json."""

    def _verify(headers, company="tcs", domain="tcs.com", status="CURRENT"):
        email = f"emp-{uuid.uuid4().hex[:8]}@{domain}"
        init = client.post(
            "/api/verifications/initiate",
            headers=headers,
            json={"company_slug": company, "work_email": email, "employment_status": status},
        )
        assert init.status_code == 200, init.text
        data = init.json()
        r = client.post(
            "/api/verifications/confirm",
            headers=headers,
            json={"request_id": data["request_id"], "otp_code": data["dev_otp_preview"]},
        )
        assert r.status_code == 200, r.text
        return r.json()

    return _verify
