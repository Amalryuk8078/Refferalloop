"""Authentication routes (register, login, profile)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import log_audit
from app.database import get_db
from app.deps import get_current_user
from app.models import Company, CompanyMembership, User
from app.schemas import AuthTokenResponse, LoginRequest, RegisterRequest, UserMeResponse
from app.security import (
    create_access_token,
    generate_public_alias,
    hash_email,
    hash_password,
    mask_email_internal,
    verify_password,
)
from app.services import serialize_membership

router = APIRouter(prefix="/api/auth", tags=["Auth"])


def build_user_me(db: Session, user: User) -> UserMeResponse:
    memberships = list(
        db.scalars(
            select(CompanyMembership)
            .where(CompanyMembership.user_id == user.id)
            .order_by(CompanyMembership.updated_at.desc())
        ).all()
    )
    summaries = []
    for m in memberships:
        co = db.get(Company, m.company_id)
        if co:
            summaries.append(serialize_membership(m, co))
    return UserMeResponse(
        id=user.id,
        public_alias=user.public_alias,
        role=user.role,
        account_email_masked=user.account_email_masked,
        created_at=user.created_at,
        memberships=summaries,
    )


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email_h = hash_email(payload.email)
    existing = db.scalar(select(User).where(User.account_email_hash == email_h))
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    alias = (payload.public_alias or "").strip()
    if alias:
        if db.scalar(select(User).where(User.public_alias == alias)):
            raise HTTPException(status_code=409, detail="This public alias is already taken.")
    else:
        alias = generate_public_alias(email_h)
        while db.scalar(select(User).where(User.public_alias == alias)):
            alias = generate_public_alias()

    user = User(
        account_email_hash=email_h,
        account_email_masked=mask_email_internal(payload.email),
        password_hash=hash_password(payload.password),
        public_alias=alias,
        role="USER",
    )
    db.add(user)
    db.flush()
    log_audit(db, "USER_REGISTERED", "USER", user.id, actor_id=user.id, metadata={"alias": alias})
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.role)
    return AuthTokenResponse(access_token=token, user=build_user_me(db, user))


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email_h = hash_email(payload.email)
    user = db.scalar(select(User).where(User.account_email_hash == email_h))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated.")

    token = create_access_token(user.id, user.role)
    return AuthTokenResponse(access_token=token, user=build_user_me(db, user))


@router.get("/me", response_model=UserMeResponse)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return build_user_me(db, user)
