"""Idempotent development seed data: company directory, domains, positions, demo accounts."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    Company,
    CompanyDomain,
    CompanyMembership,
    Discussion,
    InterviewExperience,
    Position,
    PositionReview,
    Referral,
    User,
    VerificationRequest,
)
from app.security import content_fingerprint, hash_email, hash_password, mask_email_internal

COMPANIES = [
    dict(slug="tcs", name="Tata Consultancy Services", short_name="TCS", industry="IT Services & Consulting",
         headquarters="Mumbai, India", website="https://www.tcs.com", employee_count_band="500,000+",
         brand_color="#3B5BA9", logo_monogram="TCS",
         overview="Global IT services, consulting and business solutions organisation with delivery centres across India and worldwide.",
         domains=[("tcs.com", True, False, False, "ACTIVE", None)]),
    dict(slug="infosys", name="Infosys", short_name="Infosys", industry="IT Services & Consulting",
         headquarters="Bengaluru, India", website="https://www.infosys.com", employee_count_band="300,000+",
         brand_color="#2F7DBD", logo_monogram="INF",
         overview="Digital services and consulting company helping enterprises navigate digital transformation.",
         domains=[("infosys.com", True, False, False, "ACTIVE", None)]),
    dict(slug="wipro", name="Wipro", short_name="Wipro", industry="IT Services & Consulting",
         headquarters="Bengaluru, India", website="https://www.wipro.com", employee_count_band="200,000+",
         brand_color="#7A4FA3", logo_monogram="WIP",
         overview="Technology services and consulting company focused on cloud, data and engineering services.",
         domains=[("wipro.com", True, False, False, "ACTIVE", None)]),
    dict(slug="google", name="Google", short_name="Google", industry="Internet & Software",
         headquarters="Mountain View, USA", website="https://about.google", employee_count_band="100,000+",
         brand_color="#2E8B57", logo_monogram="G",
         overview="Technology company building search, cloud, ads, Android and AI products.",
         domains=[("google.com", True, False, False, "ACTIVE", None)]),
    dict(slug="google-deepmind", name="Google DeepMind", short_name="DeepMind", industry="AI Research",
         headquarters="London, UK", website="https://deepmind.google", employee_count_band="1,000+",
         brand_color="#3E6E9E", logo_monogram="GDM", parent="google", relationship_type="SUBSIDIARY",
         relationship_note="AI research lab under Google. Staff may hold google.com addresses, so google.com is shared and needs manual review here.",
         overview="AI research laboratory working on foundational models and scientific discovery.",
         domains=[("deepmind.com", True, False, False, "ACTIVE", None),
                  ("google.com", False, True, False, "ACTIVE", "Shared with parent company Google.")]),
    dict(slug="ltimindtree", name="LTIMindtree", short_name="LTIMindtree", industry="IT Services & Consulting",
         headquarters="Mumbai, India", website="https://www.ltimindtree.com", employee_count_band="80,000+",
         brand_color="#B4572E", logo_monogram="LTM", relationship_type="ACQUIRED",
         relationship_note="Formed by merger of L&T Infotech and Mindtree. Legacy mindtree.com/lntinfotech.com addresses need manual review.",
         overview="Technology consulting and digital solutions company formed through a merger.",
         domains=[("ltimindtree.com", True, False, False, "ACTIVE", None),
                  ("mindtree.com", False, False, False, "LEGACY", "Pre-merger domain."),
                  ("lntinfotech.com", False, False, False, "LEGACY", "Pre-merger domain.")]),
]

TCS_POSITIONS = [
    ("Python Backend Developer", "Engineering", "2-5 years", ["Python", "Django", "FastAPI", "PostgreSQL", "REST"]),
    ("Java Developer", "Engineering", "2-6 years", ["Java", "Spring Boot", "Microservices", "Oracle"]),
    ("Software Engineer", "Engineering", "0-2 years", ["Data Structures", "Java or Python", "SQL"]),
    ("DevOps Engineer", "Cloud & Infrastructure", "3-7 years", ["AWS", "Kubernetes", "Terraform", "Jenkins"]),
    ("QA Engineer", "Quality Engineering", "1-4 years", ["Selenium", "TestNG", "API Testing", "JIRA"]),
    ("Data Engineer", "Data & Analytics", "3-6 years", ["Spark", "Python", "Airflow", "Snowflake"]),
]

DEMO_PASSWORD = "Referloop@123"


def _position(company_id: str, title: str, dept: str, exp: str, skills: list[str]) -> Position:
    slug = title.lower().replace(" ", "-")
    return Position(
        company_id=company_id, slug=slug, title=title, department=dept, required_experience=exp,
        technical_skills=json.dumps(skills),
        responsibilities=f"Design, build and maintain solutions as a {title} within client delivery teams; collaborate with architects and QA.",
        interview_process="Online aptitude/coding test → technical interview → managerial round → HR discussion.",
        salary_range="Not disclosed", work_arrangement="Hybrid",
        career_progression=f"{title} → Senior {title} → Lead → Architect / Manager",
    )


def _user(db: Session, email: str, alias: str, role: str = "USER") -> User:
    h = hash_email(email)
    u = db.scalar(select(User).where(User.account_email_hash == h))
    if u:
        return u
    u = User(account_email_hash=h, account_email_masked=mask_email_internal(email),
             password_hash=hash_password(DEMO_PASSWORD), public_alias=alias, role=role)
    db.add(u)
    db.flush()
    return u


def _verify(db: Session, user: User, company: Company, work_email: str, status: str = "CURRENT") -> CompanyMembership:
    now = datetime.now(timezone.utc)
    req = VerificationRequest(
        user_id=user.id, company_id=company.id, work_email_hash=hash_email(work_email),
        work_email_masked=mask_email_internal(work_email), domain=work_email.split("@")[1],
        employment_status=status, method="EMAIL_OTP", status="VERIFIED", completed_at=now,
    )
    db.add(req)
    db.flush()
    badge = f"{'Former ' if status == 'FORMER' else ''}Verified {company.short_name} Employee"
    m = CompanyMembership(
        user_id=user.id, company_id=company.id, badge_label=badge, employment_status=status,
        status="VERIFIED", verification_method="EMAIL_OTP", active_verification_request_id=req.id,
        work_email_hash=req.work_email_hash, verified_at=now,
        expires_at=now + timedelta(days=settings.membership_expiry_days),
    )
    db.add(m)
    db.flush()
    return m


def seed(db: Session) -> None:
    if db.scalar(select(Company.id).limit(1)):
        seed_interviews(db)  # backfill for databases seeded before interviews existed
        return
    by_slug: dict[str, Company] = {}
    for spec in COMPANIES:
        spec = dict(spec)
        domains = spec.pop("domains")
        parent = spec.pop("parent", None)
        c = Company(**spec)
        if parent:
            c.parent_company_id = by_slug[parent].id
        db.add(c)
        db.flush()
        for domain, primary, shared, ambiguous, status, notes in domains:
            db.add(CompanyDomain(company_id=c.id, domain=domain, is_primary=primary, is_shared=shared,
                                 is_ambiguous=ambiguous, requires_manual_review=shared or ambiguous,
                                 status=status, notes=notes))
        by_slug[c.slug] = c

    tcs = by_slug["tcs"]
    positions = [_position(tcs.id, *p) for p in TCS_POSITIONS]
    db.add_all(positions)
    for slug in ("infosys", "wipro"):
        db.add_all([_position(by_slug[slug].id, *p) for p in TCS_POSITIONS[:3]])
    db.add(_position(by_slug["google"].id, "Software Engineer", "Engineering", "2+ years",
                     ["Algorithms", "System Design", "C++ / Java / Go / Python"]))
    db.flush()

    _user(db, "moderator@referloop.dev", "Moderator", role="ADMIN")
    _user(db, "demo@referloop.dev", "Demo Seeker")

    reviewers = [
        (_user(db, f"tcs.member{i}@referloop.dev", alias), status)
        for i, (alias, status) in enumerate(
            [("Contributor #7A1C", "CURRENT"), ("Contributor #B39E", "CURRENT"), ("Contributor #44F0", "FORMER")], 1
        )
    ]
    memberships = [_verify(db, u, tcs, f"member{i}@tcs.com", s) for i, (u, s) in enumerate(reviewers, 1)]
    backend = positions[0]

    review_texts = [
        ("Solid learning curve on client projects", "Structured training, stable projects, good exposure to enterprise Python stacks.",
         "Slow appraisal cycles and allocation depends heavily on project demand.", (4, 3, 4, 3, 3, 4, 3, 3)),
        ("Good stability, average pay", "Job security, large internal mobility, mature processes and documentation.",
         "Salary hikes are modest compared to product companies; some legacy code.", (3, 4, 4, 2, 4, 3, 3, 4)),
        ("Great place to start a career", "Excellent onboarding programme and mentors who invest time in freshers.",
         "Role can drift toward support work depending on the account you land in.", (3, 3, 3, 3, 3, 5, 4, 3)),
    ]
    for (user, _), m, (headline, pros, cons, r) in zip(reviewers, memberships, review_texts):
        db.add(PositionReview(
            company_id=tcs.id, position_id=backend.id, user_id=user.id, membership_id=m.id,
            verification_request_id=m.active_verification_request_id, employment_status=m.employment_status,
            tenure_label="2-4 years", headline=headline, pros=pros, cons=cons,
            technical_environment=r[0], actual_responsibilities=r[1], work_life_balance=r[2],
            salary_benefits=r[3], management=r[4], learning_opportunities=r[5], career_growth=r[6],
            work_pressure=r[7], overall_rating=round(sum(r) / 8, 2),
            content_hash=content_fingerprint(tcs.id, headline, pros, cons),
        ))

    u1, m1 = reviewers[0][0], memberships[0]
    title, desc = "Python Backend Developer – Digital Platforms", "Hiring for FastAPI/Django microservices on a banking modernisation programme. Strong SQL required."
    db.add(Referral(
        company_id=tcs.id, position_id=backend.id, user_id=u1.id, membership_id=m1.id,
        verification_request_id=m1.active_verification_request_id, title=title, department="Engineering",
        location="Chennai / Pune", experience_required="3-6 years", work_arrangement="Hybrid", job_code="TCS-PY-2291",
        description=desc, application_instructions="Share your resume via the ReferLoop request flow; I'll submit it through the internal referral portal.",
        content_hash=content_fingerprint(tcs.id, title, desc),
        expires_at=datetime.now(timezone.utc) + timedelta(days=30),
    ))
    for cat, t, b, extra in [
        ("INTERVIEW_QUESTION", "Asked: explain GIL and when to use multiprocessing",
         "Follow-up was to design a rate limiter for an API gateway and discuss Redis vs in-memory approaches.", {}),
        ("SALARY_INSIGHT", "Backend developer, 4 YOE, Pune",
         "Fixed component plus variable pay linked to unit performance. Hike on promotion was around 15%.",
         {"salary_amount_text": "₹9–12 LPA"}),
    ]:
        db.add(Discussion(
            company_id=tcs.id, position_id=backend.id, user_id=u1.id, membership_id=m1.id,
            verification_request_id=m1.active_verification_request_id, category=cat, title=t, body=b,
            content_hash=content_fingerprint(tcs.id, t, b), **extra,
        ))
    db.commit()
    seed_interviews(db)


INTERVIEWS = [
    dict(position="Python Backend Developer", level="3-5 years", period="Nov 2026", rounds=3, difficulty="MEDIUM",
         outcome="OFFER", topics=["Python", "FastAPI", "SQL", "System Design"],
         questions=["Explain the GIL and when you would use multiprocessing over threads.",
                    "Design a rate limiter for an API gateway; compare Redis and in-memory approaches.",
                    "Write a SQL query returning the second-highest salary per department."],
         summary="Online test with two coding problems, then a technical round on REST design, ORMs and SQL joins. "
                 "Interviewers cared more about trade-offs and production debugging than trivia.",
         hr="Managerial round focused on project ownership and client communication; offer letter arrived within 10 days."),
    dict(position="Java Developer", level="2-4 years", period="Oct 2026", rounds=4, difficulty="MEDIUM",
         outcome="PENDING", topics=["Java", "Spring Boot", "Microservices", "DSA"],
         questions=["How does Spring manage bean lifecycles and scopes?",
                    "Reverse a linked list in groups of k.",
                    "How would you make an order service idempotent across retries?"],
         summary="Two technical rounds: core Java/collections deep dive, then Spring Boot microservices design with "
                 "a focus on resilience patterns (circuit breakers, retries).",
         hr="HR discussed relocation flexibility and notice period; timeline was clearly communicated."),
    dict(position="Software Engineer", level="0-1 years (fresher)", period="Dec 2026", rounds=2, difficulty="EASY",
         outcome="OFFER", topics=["Aptitude", "DSA", "OOP", "SQL"],
         questions=["Explain the four pillars of OOP with examples.",
                    "Find duplicates in an array in O(n) time."],
         summary="National qualifier test (aptitude + coding), followed by a combined technical and managerial interview "
                 "covering final-year project, OOP basics and simple SQL.",
         hr=None),
]


def seed_interviews(db: Session) -> None:
    if db.scalar(select(InterviewExperience.id).limit(1)):
        return
    tcs = db.scalar(select(Company).where(Company.slug == "tcs"))
    if not tcs:
        return
    members = list(db.scalars(
        select(CompanyMembership).where(CompanyMembership.company_id == tcs.id, CompanyMembership.status == "VERIFIED")
    ).all())
    if not members:
        return
    for i, spec in enumerate(INTERVIEWS):
        m = members[i % len(members)]
        pos = db.scalar(select(Position).where(Position.company_id == tcs.id, Position.title == spec["position"]))
        db.add(InterviewExperience(
            company_id=tcs.id, position_id=pos.id if pos else None, user_id=m.user_id, membership_id=m.id,
            verification_request_id=m.active_verification_request_id, position_title=spec["position"],
            experience_level=spec["level"], interview_period=spec["period"], rounds_count=spec["rounds"],
            difficulty=spec["difficulty"], outcome=spec["outcome"], topics=json.dumps(spec["topics"]),
            questions_asked=json.dumps(spec["questions"]), technical_summary=spec["summary"], hr_experience=spec["hr"],
            content_hash=content_fingerprint(tcs.id, spec["position"], spec["summary"]),
        ))
    db.commit()
