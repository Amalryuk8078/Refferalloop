"""Verification module: OTP lifecycle, domain rules, manual review, expiry, revocation, privacy."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.database import SessionLocal
from app.models import CompanyMembership, OtpToken, VerificationRequest

REFERRAL = {
    "title": "FastAPI Platform Engineer",
    "department": "Digital Engineering",
    "location": "Kochi",
    "experience_required": "2-4 years",
    "description": "Building internal API gateways and verification services with FastAPI.",
    "application_instructions": "Send a concise resume with API project links.",
}


def _initiate(client, headers, company, email, status="CURRENT", evidence=None):
    body = {"company_slug": company, "work_email": email, "employment_status": status}
    if evidence:
        body["evidence_note"] = evidence
    return client.post("/api/verifications/initiate", headers=headers, json=body)


def test_health_and_seeded_directory(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    slugs = {c["slug"] for c in client.get("/api/companies").json()}
    assert {"tcs", "infosys", "wipro", "google", "google-deepmind", "ltimindtree"} <= slugs


def test_otp_flow_issues_company_specific_badge(client, new_user):
    h = new_user()
    email = "alice.worker@tcs.com"
    init = _initiate(client, h, "tcs", email).json()
    assert init["method"] == "EMAIL_OTP" and init["status"] == "OTP_SENT"

    wrong = "000000" if init["dev_otp_preview"] != "000000" else "111111"
    bad = client.post("/api/verifications/confirm", headers=h, json={"request_id": init["request_id"], "otp_code": wrong})
    assert bad.status_code == 400 and "attempt" in bad.json()["detail"]

    ok = client.post("/api/verifications/confirm", headers=h,
                     json={"request_id": init["request_id"], "otp_code": init["dev_otp_preview"]})
    assert ok.status_code == 200
    m = ok.json()
    assert m["badge_label"] == "Verified TCS Employee" and m["status"] == "VERIFIED"
    assert m["expires_at"] is not None

    # Reusing a consumed request fails
    again = client.post("/api/verifications/confirm", headers=h,
                        json={"request_id": init["request_id"], "otp_code": init["dev_otp_preview"]})
    assert again.status_code == 400

    # Raw work email is never returned or stored
    me = client.get("/api/auth/me", headers=h).json()
    assert email not in str(me)
    with SessionLocal() as db:
        req = db.get(VerificationRequest, init["request_id"])
        assert email not in (req.work_email_masked, req.work_email_hash)

    history = client.get("/api/verifications/history", headers=h).json()
    assert {e["event_type"] for e in history} >= {"OTP_REQUESTED", "OTP_VERIFIED"}


def test_badge_never_crosses_companies(client, new_user, verify):
    h = new_user()
    verify(h, "tcs", "tcs.com")
    assert client.post("/api/companies/tcs/referrals", headers=h, json=REFERRAL).status_code == 201
    cross = client.post("/api/companies/infosys/referrals", headers=h, json=REFERRAL)
    assert cross.status_code == 403
    viewer = client.get("/api/companies/infosys/viewer", headers=h).json()
    assert viewer["membership"] is None and viewer["permissions"] == []


def test_multiple_memberships_per_user(client, new_user, verify):
    h = new_user()
    verify(h, "tcs", "tcs.com")
    verify(h, "wipro", "wipro.com")
    badges = {m["badge_label"] for m in client.get("/api/verifications/memberships", headers=h).json()}
    assert badges == {"Verified TCS Employee", "Verified Wipro Employee"}


def test_otp_expiry_and_max_attempts(client, new_user):
    h = new_user()
    init = _initiate(client, h, "infosys", "x1@infosys.com").json()
    with SessionLocal() as db:
        tok = db.scalar(select(OtpToken).where(OtpToken.verification_request_id == init["request_id"]))
        tok.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    r = client.post("/api/verifications/confirm", headers=h,
                    json={"request_id": init["request_id"], "otp_code": init["dev_otp_preview"]})
    assert r.status_code == 400 and "expired" in r.json()["detail"].lower()

    init2 = _initiate(client, h, "infosys", "x1@infosys.com").json()
    wrong = "000000" if init2["dev_otp_preview"] != "000000" else "111111"
    for _ in range(5):
        client.post("/api/verifications/confirm", headers=h, json={"request_id": init2["request_id"], "otp_code": wrong})
    r = client.post("/api/verifications/confirm", headers=h,
                    json={"request_id": init2["request_id"], "otp_code": init2["dev_otp_preview"]})
    assert r.status_code == 429


def test_initiate_rate_limit(client, new_user):
    h = new_user()
    for i in range(3):
        assert _initiate(client, h, "wipro", f"rl{i}@wipro.com").status_code == 200
    assert _initiate(client, h, "wipro", "rl9@wipro.com").status_code == 429


def test_same_work_email_cannot_verify_two_accounts(client, new_user):
    a, b = new_user(), new_user()
    init = _initiate(client, a, "google", "shared.person@google.com").json()
    client.post("/api/verifications/confirm", headers=a,
                json={"request_id": init["request_id"], "otp_code": init["dev_otp_preview"]})
    assert _initiate(client, b, "google", "Shared.Person@google.com").status_code == 409


def test_ambiguous_domains_require_manual_review(client, new_user):
    h = new_user()
    # shared parent domain on a subsidiary
    shared = _initiate(client, h, "google-deepmind", "r@google.com")
    assert shared.status_code == 422  # evidence required for manual review
    shared = _initiate(client, h, "google-deepmind", "r@google.com", evidence="Research team, joined 2023").json()
    assert shared["method"] == "MANUAL" and shared["ambiguity_flag"] and shared["dev_otp_preview"] is None
    # legacy (acquired) domain
    legacy = _initiate(client, h, "ltimindtree", "r@mindtree.com", evidence="Joined pre-merger in 2019").json()
    assert legacy["method"] == "MANUAL"
    # unsupported domain
    unknown = _initiate(client, h, "wipro", "r@gmail.com", evidence="Contractor badge id W-22").json()
    assert unknown["method"] == "MANUAL"
    # former-employee claim cannot be proven by OTP
    former = _initiate(client, h, "tcs", "r@tcs.com", status="FORMER", evidence="Relieving letter 2024").json()
    assert former["method"] == "MANUAL"


def test_manual_approval_and_rejection(client, new_user, mod_headers):
    h = new_user()
    req = _initiate(client, h, "google-deepmind", "m@google.com", evidence="DeepMind London team").json()
    assert client.get("/api/moderation/verification-requests", headers=h).status_code == 403

    queue = client.get("/api/moderation/verification-requests", headers=mod_headers).json()
    item = next(q for q in queue if q["id"] == req["request_id"])
    assert "@" in item["work_email_masked"] and "m@google.com" != item["work_email_masked"]

    r = client.post(f"/api/moderation/verification-requests/{req['request_id']}/decision",
                    headers=mod_headers, json={"decision": "APPROVE", "note": "Confirmed via team page"})
    assert r.status_code == 200 and r.json()["status"] == "VERIFIED"
    mems = client.get("/api/verifications/memberships", headers=h).json()
    dm = next(m for m in mems if m["company_slug"] == "google-deepmind")
    assert dm["badge_label"] == "Verified DeepMind Employee" and dm["verification_method"] == "MANUAL"
    # Shared google.com did NOT grant a Google badge
    assert all(m["company_slug"] != "google" for m in mems)

    h2 = new_user()
    req2 = _initiate(client, h2, "wipro", "z@unknown.io", evidence="no proof").json()
    r = client.post(f"/api/moderation/verification-requests/{req2['request_id']}/decision",
                    headers=mod_headers, json={"decision": "REJECT", "note": "Insufficient evidence"})
    assert r.json()["status"] == "REJECTED"
    assert client.get("/api/companies/wipro/viewer", headers=h2).json()["permissions"] == []


def test_expiry_blocks_and_reverification_restores(client, new_user, verify):
    h = new_user()
    m = verify(h, "infosys", "infosys.com")
    with SessionLocal() as db:
        row = db.get(CompanyMembership, m["id"])
        row.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
        db.commit()
    body = {"category": "DISCUSSION", "title": "Expired members cannot post",
            "body": "This should be blocked until re-verification."}
    r = client.post("/api/companies/infosys/discussions", headers=h, json=body)
    assert r.status_code == 403 and "EXPIRED" in r.json()["detail"]
    m2 = verify(h, "infosys", "infosys.com")
    assert m2["id"] == m["id"] and m2["status"] == "VERIFIED"
    assert client.post("/api/companies/infosys/discussions", headers=h, json=body).status_code == 201
    events = [e["event_type"] for e in client.get("/api/verifications/history", headers=h).json()]
    assert "REVERIFIED" in events


def test_revocation_and_appeal(client, new_user, verify, mod_headers):
    h = new_user()
    m = verify(h, "wipro", "wipro.com")
    r = client.post(f"/api/moderation/memberships/{m['id']}/revoke", headers=mod_headers,
                    json={"reason": "Employment could not be confirmed"})
    assert r.status_code == 200 and r.json()["status"] == "REVOKED"

    post = {"category": "DISCUSSION", "title": "Revoked user post", "body": "Should be blocked by revocation."}
    assert client.post("/api/companies/wipro/discussions", headers=h, json=post).status_code == 403
    # cannot bypass revocation by re-verifying
    assert _initiate(client, h, "wipro", "again@wipro.com").status_code == 403

    appeal = client.post("/api/appeals", headers=h, json={
        "appeal_type": "VERIFICATION_REVOCATION", "target_id": m["id"],
        "reason": "I am still employed and can provide a current payslip."})
    assert appeal.status_code == 201
    assert client.post("/api/appeals", headers=h, json={
        "appeal_type": "VERIFICATION_REVOCATION", "target_id": m["id"],
        "reason": "Duplicate appeal should be rejected."}).status_code == 409
    d = client.post(f"/api/moderation/appeals/{appeal.json()['id']}/decision", headers=mod_headers,
                    json={"decision": "APPROVE", "note": "Payslip verified"})
    assert d.status_code == 200
    assert client.post("/api/companies/wipro/discussions", headers=h, json=post).status_code == 201

    logs = client.get("/api/moderation/audit-logs?limit=500", headers=mod_headers).json()
    assert {"MEMBERSHIP_REVOKED", "APPEAL_APPROVED"} <= {a["action"] for a in logs}
