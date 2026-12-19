"""OTP delivery runs as a background task with retries and never breaks the request."""

from __future__ import annotations

import uuid

import app.mailer as mailer


def test_otp_sent_in_background_after_response(client, new_user, monkeypatch):
    sent = []
    monkeypatch.setattr(mailer, "send_otp_email", lambda to, otp, company, exp: sent.append((to, otp, company)))
    h = new_user()
    email = f"bg-{uuid.uuid4().hex[:6]}@tcs.com"
    r = client.post("/api/verifications/initiate", headers=h,
                    json={"company_slug": "tcs", "work_email": email, "employment_status": "CURRENT"})
    assert r.status_code == 200
    # TestClient runs background tasks after the response is produced
    assert sent == [(email, r.json()["dev_otp_preview"], "Tata Consultancy Services")]


def test_smtp_failure_does_not_fail_request_and_is_recorded(client, new_user, monkeypatch):
    calls = {"n": 0}

    def boom(*_a, **_k):
        calls["n"] += 1
        raise ConnectionError("SMTP down")

    monkeypatch.setattr(mailer, "send_otp_email", boom)
    monkeypatch.setattr("time.sleep", lambda _s: None)
    h = new_user()
    r = client.post("/api/verifications/initiate", headers=h,
                    json={"company_slug": "wipro", "work_email": "down@wipro.com", "employment_status": "CURRENT"})
    assert r.status_code == 200  # request itself still succeeds
    assert calls["n"] == 3  # retried
    events = [e["event_type"] for e in client.get("/api/verifications/history", headers=h).json()]
    assert "OTP_DELIVERY_FAILED" in events
    detail = next(e["detail"] for e in client.get("/api/verifications/history", headers=h).json() if e["event_type"] == "OTP_DELIVERY_FAILED")
    assert "down@wipro.com" not in detail  # only the masked address is recorded


def test_manual_review_requests_send_no_email(client, new_user, monkeypatch):
    sent = []
    monkeypatch.setattr(mailer, "send_otp_email", lambda *a: sent.append(a))
    h = new_user()
    r = client.post("/api/verifications/initiate", headers=h, json={
        "company_slug": "ltimindtree", "work_email": "x@mindtree.com", "employment_status": "CURRENT",
        "evidence_note": "Joined pre-merger"})
    assert r.json()["method"] == "MANUAL" and sent == []
