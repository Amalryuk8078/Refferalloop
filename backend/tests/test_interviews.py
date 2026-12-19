"""Structured interview experiences."""

from __future__ import annotations

import uuid


def _payload(**kw):
    tag = uuid.uuid4().hex[:6]
    return {
        "position_title": "Backend Engineer",
        "experience_level": "3-5 years",
        "interview_period": "Nov 2026",
        "rounds_count": 4,
        "difficulty": "HARD",
        "outcome": "OFFER",
        "topics": ["System Design", "Python", " "],
        "questions_asked": ["Design a webhook retry system", ""],
        "technical_summary": f"Deep system design round with focus on idempotency and retries {tag}.",
        "hr_experience": "Clear timeline.",
        **kw,
    }


def test_seeded_interviews_and_filters(client):
    rows = client.get("/api/interviews").json()
    assert len(rows) >= 3
    first = rows[0]
    assert {"company_name", "rounds_count", "difficulty", "questions_asked", "badge_label"} <= set(first)
    assert "email" not in str(first).lower()
    assert all(r["difficulty"] == "EASY" for r in client.get("/api/interviews?difficulty=easy").json())
    assert all("SQL" in r["topics"] for r in client.get("/api/interviews?topic=sql").json())
    assert client.get("/api/interviews?q=java").json()[0]["position_title"] == "Java Developer"
    assert all(r["company_slug"] == "tcs" for r in client.get("/api/interviews?company=tcs").json())
    assert "DSA" in client.get("/api/interviews/topics").json()


def test_share_interview_requires_company_membership(client, new_user, verify):
    h = new_user()
    assert client.post("/api/companies/google/interviews", headers=h, json=_payload()).status_code == 403
    verify(h, "google", "google.com")
    r = client.post("/api/companies/google/interviews", headers=h, json=_payload())
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["badge_label"] == "Verified Google Employee"
    assert body["topics"] == ["System Design", "Python"] and body["questions_asked"] == ["Design a webhook retry system"]
    # TCS badge doesn't apply: Google member cannot post into Infosys
    assert client.post("/api/companies/infosys/interviews", headers=h, json=_payload()).status_code == 403
    # duplicate
    dup = {**_payload(), "technical_summary": body["technical_summary"]}
    assert client.post("/api/companies/google/interviews", headers=h, json=dup).status_code == 409
    # validation
    assert client.post("/api/companies/google/interviews", headers=h, json=_payload(rounds_count=0)).status_code == 422
    assert client.post("/api/companies/google/interviews", headers=h, json=_payload(difficulty="Insane")).status_code == 422
    assert client.get("/api/companies/google/interviews").json()[0]["id"] == body["id"]


def test_interviews_can_be_reported(client, new_user, verify):
    h = new_user()
    verify(h, "wipro", "wipro.com")
    item = client.post("/api/companies/wipro/interviews", headers=h, json=_payload()).json()
    r = client.post("/api/reports", headers=new_user(), json={"target_type": "INTERVIEW", "target_id": item["id"], "reason": "MISLEADING"})
    assert r.status_code == 201
