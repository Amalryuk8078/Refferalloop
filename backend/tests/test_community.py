"""Company community contributions: positions, referrals, reviews, discussions, reports."""

from __future__ import annotations

import uuid

REVIEW_RATINGS = dict(
    technical_environment=4, actual_responsibilities=4, work_life_balance=3, salary_benefits=3,
    management=4, learning_opportunities=5, career_growth=4, work_pressure=3,
)


def _review(**kw):
    tag = uuid.uuid4().hex[:6]
    return {"headline": f"Honest review {tag}", "pros": f"Great learning culture {tag}",
            "cons": f"Slow appraisal cycles {tag}", **REVIEW_RATINGS, **kw}


def _referral(**kw):
    tag = uuid.uuid4().hex[:6]
    return {"title": f"Backend Engineer {tag}", "department": "Engineering", "location": "Pune",
            "experience_required": "3+ years", "description": f"Microservices role on payments platform {tag}.",
            "application_instructions": "Apply through the referral request flow.", **kw}


def test_company_page_tabs_data(client):
    d = client.get("/api/companies/tcs").json()
    assert d["position_count"] >= 6 and d["verified_contributor_count"] >= 3
    titles = {p["title"] for p in client.get("/api/companies/tcs/positions").json()}
    assert {"Python Backend Developer", "Java Developer", "DevOps Engineer", "QA Engineer", "Data Engineer"} <= titles
    contributors = client.get("/api/companies/tcs/contributors").json()
    assert contributors and all("email" not in str(c).lower() for c in contributors)
    assert client.get("/api/companies/nope").status_code == 404


def test_reviews_are_anonymous_and_aggregate_is_gated(client, new_user, verify):
    agg = client.get("/api/companies/tcs/reviews").json()
    assert agg["aggregate"]["eligible"] is True
    for r in agg["reviews"]:
        assert not {"user_id", "contributor_alias", "membership_id", "email"} & set(r)

    infy = client.get("/api/companies/infosys/reviews").json()["aggregate"]
    assert infy["eligible"] is False and infy["overall_average"] is None

    h = new_user()
    verify(h, "infosys", "infosys.com")
    pos = client.get("/api/companies/infosys/positions").json()[0]
    r = client.post("/api/companies/infosys/reviews", headers=h, json=_review(position_id=pos["id"]))
    assert r.status_code == 201
    assert r.json()["badge_label"] == "Verified Infosys Employee"
    assert r.json()["overall_rating"] == round(sum(REVIEW_RATINGS.values()) / 8, 2)
    # one review per position
    assert client.post("/api/companies/infosys/reviews", headers=h,
                       json=_review(position_id=pos["id"])).status_code == 409
    # position from another company is rejected
    tcs_pos = client.get("/api/companies/tcs/positions").json()[0]
    assert client.post("/api/companies/infosys/reviews", headers=h,
                       json=_review(position_id=tcs_pos["id"])).status_code == 404
    # invalid rating
    assert client.post("/api/companies/infosys/reviews", headers=h,
                       json=_review(management=6)).status_code == 422


def test_unverified_users_cannot_contribute(client, new_user):
    h = new_user()
    assert client.post("/api/companies/tcs/reviews", headers=h, json=_review()).status_code == 403
    assert client.post("/api/companies/tcs/referrals", headers=h, json=_referral()).status_code == 403
    assert client.post("/api/companies/tcs/referrals", json=_referral()).status_code == 401


def test_position_suggestions_are_moderated_and_versioned(client, new_user, verify, mod_headers):
    h = new_user()
    verify(h, "wipro", "wipro.com")
    fields = {
        "title": f"Site Reliability Engineer {uuid.uuid4().hex[:4]}", "department": "Cloud",
        "required_experience": "4-8 years", "technical_skills": ["Kubernetes", "Prometheus", " "],
        "responsibilities": "Own uptime SLOs for client platforms.",
        "interview_process": "Coding round, systems design, managerial.",
        "salary_range": "₹14-22 LPA", "work_arrangement": "Hybrid",
        "career_progression": "SRE → Senior SRE → SRE Lead",
    }
    r = client.post("/api/companies/wipro/positions/suggestions", headers=h,
                    json={**fields, "change_summary": "New SRE role in cloud practice"})
    assert r.status_code == 201 and r.json()["status"] == "PENDING"
    rev_id = r.json()["id"]
    assert fields["title"] not in {p["title"] for p in client.get("/api/companies/wipro/positions").json()}

    # contributor cannot moderate
    assert client.post(f"/api/moderation/position-revisions/{rev_id}/decision", headers=h,
                       json={"decision": "APPROVE"}).status_code == 403
    a = client.post(f"/api/moderation/position-revisions/{rev_id}/decision", headers=mod_headers,
                    json={"decision": "APPROVE", "note": "Looks good"})
    assert a.status_code == 200
    pos = next(p for p in client.get("/api/companies/wipro/positions").json() if p["title"] == fields["title"])
    assert pos["version"] == 1 and pos["technical_skills"] == ["Kubernetes", "Prometheus"]

    # duplicate CREATE is rejected
    assert client.post("/api/companies/wipro/positions/suggestions", headers=h,
                       json={**fields, "change_summary": "dup"}).status_code in (409, 422)
    upd = client.post("/api/companies/wipro/positions/suggestions", headers=h,
                      json={**fields, "salary_range": "₹16-25 LPA", "position_id": pos["id"],
                            "change_summary": "Updated salary band"})
    assert upd.status_code == 201 and upd.json()["change_type"] == "UPDATE"
    client.post(f"/api/moderation/position-revisions/{upd.json()['id']}/decision", headers=mod_headers,
                json={"decision": "APPROVE"})
    updated = client.get(f"/api/companies/wipro/positions/{pos['id']}").json()
    assert updated["version"] == 2 and updated["salary_range"] == "₹16-25 LPA"
    assert len(client.get(f"/api/companies/wipro/positions/{pos['id']}/revisions").json()) == 2


def test_former_employees_cannot_publish_referrals(client, new_user, mod_headers):
    h = new_user()
    req = client.post("/api/verifications/initiate", headers=h, json={
        "company_slug": "tcs", "work_email": "old@tcs.com", "employment_status": "FORMER",
        "evidence_note": "Relieving letter 2024"}).json()
    client.post(f"/api/moderation/verification-requests/{req['request_id']}/decision",
                headers=mod_headers, json={"decision": "APPROVE"})
    viewer = client.get("/api/companies/tcs/viewer", headers=h).json()
    assert viewer["membership"]["badge_label"] == "Former Verified TCS Employee"
    assert "referral.publish" not in viewer["permissions"] and "review.write" in viewer["permissions"]
    assert client.post("/api/companies/tcs/referrals", headers=h, json=_referral()).status_code == 403
    assert client.post("/api/companies/tcs/reviews", headers=h,
                       json=_review(employment_status="CURRENT")).status_code == 400
    assert client.post("/api/companies/tcs/reviews", headers=h,
                       json=_review(employment_status="FORMER")).status_code == 201


def test_discussions_comments_votes(client, new_user, verify):
    h, h2 = new_user(), new_user()
    verify(h, "google", "google.com")
    verify(h2, "google", "google.com")
    bad = client.post("/api/companies/google/discussions", headers=h, json={
        "category": "SALARY_INSIGHT", "title": "L4 compensation", "body": "Base plus stock plus bonus."})
    assert bad.status_code == 422
    d = client.post("/api/companies/google/discussions", headers=h, json={
        "category": "INTERVIEW_QUESTION", "title": "Design a URL shortener",
        "body": "Asked in the system design round, focus on hashing and storage."}).json()
    assert d["badge_label"] == "Verified Google Employee"

    c = client.post(f"/api/companies/google/discussions/{d['id']}/comments", headers=h2, json={"body": "Same here!"})
    assert c.status_code == 201
    assert client.post(f"/api/companies/google/discussions/{d['id']}/vote", headers=h2, json={"value": 1}).json()["score"] == 1
    assert client.post(f"/api/companies/google/discussions/{d['id']}/vote", headers=h2, json={"value": -1}).json()["score"] == -1
    assert client.post(f"/api/companies/google/discussions/{d['id']}/vote", headers=h2, json={"value": -1}).json()["score"] == 0
    full = client.get(f"/api/companies/google/discussions/{d['id']}").json()
    assert full["comment_count"] == 1 and full["comments"][0]["body"] == "Same here!"
    filtered = client.get("/api/companies/google/discussions?category=INTERVIEW_QUESTION").json()
    assert all(x["category"] == "INTERVIEW_QUESTION" for x in filtered)


def test_reports_autoflag_and_moderation(client, new_user, verify, mod_headers):
    author = new_user()
    verify(author, "tcs", "tcs.com")
    ref = client.post("/api/companies/tcs/referrals", headers=author, json=_referral()).json()
    assert client.post("/api/reports", headers=author, json={
        "target_type": "REFERRAL", "target_id": ref["id"], "reason": "SPAM"}).status_code == 400

    reporters = [new_user() for _ in range(3)]
    report_ids = []
    for rh in reporters:
        r = client.post("/api/reports", headers=rh, json={
            "target_type": "REFERRAL", "target_id": ref["id"], "reason": "FAKE_REFERRAL"})
        assert r.status_code == 201
        report_ids.append(r.json()["id"])
    assert client.post("/api/reports", headers=reporters[0], json={
        "target_type": "REFERRAL", "target_id": ref["id"], "reason": "SPAM"}).status_code == 409
    # auto-flagged -> hidden from public list
    assert ref["id"] not in {x["id"] for x in client.get("/api/companies/tcs/referrals").json()}

    for rid in report_ids:
        client.post(f"/api/moderation/reports/{rid}/decision", headers=mod_headers, json={"decision": "DISMISS"})
    assert ref["id"] in {x["id"] for x in client.get("/api/companies/tcs/referrals").json()}

    r = client.post("/api/reports", headers=new_user(), json={
        "target_type": "REFERRAL", "target_id": ref["id"], "reason": "MISLEADING"}).json()
    client.post(f"/api/moderation/reports/{r['id']}/decision", headers=mod_headers, json={"decision": "RESOLVE"})
    assert ref["id"] not in {x["id"] for x in client.get("/api/companies/tcs/referrals").json()}

    appeal = client.post("/api/appeals", headers=author, json={
        "appeal_type": "CONTENT_MODERATION", "target_id": ref["id"], "reason": "This is a genuine open role."})
    assert appeal.status_code == 201


def test_duplicate_content_detection(client, new_user, verify):
    a, b = new_user(), new_user()
    verify(a, "wipro", "wipro.com")
    verify(b, "wipro", "wipro.com")
    body = _referral()
    assert client.post("/api/companies/wipro/referrals", headers=a, json=body).status_code == 201
    spaced = {**body, "description": "  " + body["description"].upper() + "  "}
    assert client.post("/api/companies/wipro/referrals", headers=b, json=spaced).status_code == 409


def test_cross_company_feed_and_marketplace(client):
    feed = client.get("/api/feed").json()
    assert feed and all(d["company_name"] for d in feed)
    assert all(d["category"] == "SALARY_INSIGHT" for d in client.get("/api/feed?category=salary_insight").json())
    market = client.get("/api/referrals?q=python").json()
    assert market and all(r["status"] == "ACTIVE" for r in market)
    cards = {c["slug"]: c for c in client.get("/api/companies").json()}
    assert cards["tcs"]["overall_rating"] is not None and cards["tcs"]["top_positions"]
    assert cards["infosys"]["overall_rating"] is None  # below review threshold


def test_stats_and_referral_detail(client):
    stats = client.get("/api/stats").json()
    assert stats["companies"] >= 6 and stats["verified_employees"] >= 3 and stats["open_referrals"] >= 1
    ref = client.get("/api/referrals").json()[0]
    detail = client.get(f"/api/referrals/{ref['id']}").json()
    assert detail["id"] == ref["id"] and detail["application_instructions"]
    assert client.get("/api/referrals/does-not-exist").status_code == 404
