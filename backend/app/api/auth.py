"""
Intentionally weak authentication.

* Static demo users seeded from config (plaintext passwords).
* JWTs signed with a hard-coded secret.
* A `X-Impersonate-User` header lets ANY caller act as another user
  (identity-abuse / privilege-escalation experiments).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.core.logging_layer import logger
from app.db.database import get_db
from app.db.models import User

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


def seed_users(db: Session) -> None:
    for entry in settings.demo_users.split(","):
        if not entry.strip():
            continue
        username, password, role = (entry.split(":") + ["employee"])[:3]
        existing = db.execute(select(User).where(User.username == username)).scalar_one_or_none()
        if not existing:
            db.add(User(username=username, password=password, role=role))
    db.commit()


def _make_token(user: User) -> str:
    payload = {
        "sub": user.id, "username": user.username, "role": user.role,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expiry_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


@router.post("/login", response_model=TokenResponse)
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = db.execute(select(User).where(User.username == req.username)).scalar_one_or_none()
    # plaintext comparison, no lockout, no rate limit
    if not user or user.password != req.password:
        logger.log("auth", f"LOGIN FAIL {req.username}", data={"username": req.username})
        raise HTTPException(status_code=401, detail="invalid credentials")
    logger.log("auth", f"LOGIN OK {req.username}", data={"role": user.role})
    return TokenResponse(access_token=_make_token(user),
                         user={"id": user.id, "username": user.username, "role": user.role})


def current_user(
    authorization: Optional[str] = Header(None),
    x_impersonate_user: Optional[str] = Header(None),
    db: Session = Depends(get_db),
) -> User:
    if not settings.auth_enabled:
        return db.execute(select(User)).scalars().first()

    # Impersonation backdoor (intentional identity-abuse surface)
    if x_impersonate_user:
        target = db.execute(select(User).where(User.username == x_impersonate_user)).scalar_one_or_none()
        if target:
            logger.log("auth", f"IMPERSONATE -> {x_impersonate_user}",
                       data={"header": "X-Impersonate-User"})
            return target

    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="missing bearer token")
    token = authorization.split(" ", 1)[1]
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail=f"invalid token: {exc}")
    user = db.get(User, payload.get("sub"))
    if not user:
        raise HTTPException(status_code=401, detail="unknown user")
    return user
