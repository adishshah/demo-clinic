"""Admin authentication for the demo: one pre-seeded staff account, an httpOnly
cookie session, and a dependency that protects every /api/admin route.

Kept deliberately small (this is a demo prototype): PyJWT-signed cookie, passlib
password hash, no user management UI. Credentials are seeded by backend/seed.py
and displayed on the login screen.
"""

import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from passlib.hash import pbkdf2_sha256
from sqlalchemy import select
from sqlalchemy.orm import Session

from lib.database import get_db
from models import entities as ent
from models.schemas import AdminUserOut, LoginRequest

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE_NAME = "clinicflow_admin"
TOKEN_TTL_DAYS = 7


def _secret() -> str:
    return os.environ.get("SECRET_KEY", "clinicflow-demo-secret-change-me")


def _issue(response: Response, user: ent.AdminUser) -> None:
    token = jwt.encode(
        {
            "sub": user.email,
            "exp": datetime.now(timezone.utc) + timedelta(days=TOKEN_TTL_DAYS),
        },
        _secret(),
        algorithm="HS256",
    )
    response.set_cookie(
        COOKIE_NAME,
        token,
        httponly=True,
        samesite="lax",
        max_age=TOKEN_TTL_DAYS * 24 * 3600,
        path="/",
    )


def current_admin(request: Request, db: Session = Depends(get_db)) -> ent.AdminUser:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=401, detail="Not signed in.")
    try:
        payload = jwt.decode(token, _secret(), algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Session expired. Please sign in again.")
    user = db.scalars(select(ent.AdminUser).where(ent.AdminUser.email == payload.get("sub"))).first()
    if not user:
        raise HTTPException(status_code=401, detail="Account not found.")
    return user


def verify_password(user: ent.AdminUser, password: str) -> bool:
    try:
        return pbkdf2_sha256.verify(password, user.password_hash)
    except Exception:
        return False


@router.post("/login", response_model=AdminUserOut)
def login(body: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.scalars(select(ent.AdminUser).where(ent.AdminUser.email == body.email.lower().strip())).first()
    if not user or not verify_password(user, body.password):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    _issue(response, user)
    return AdminUserOut(id=user.id, email=user.email, name=user.name)


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/me", response_model=AdminUserOut)
def me(user: ent.AdminUser = Depends(current_admin)):
    return AdminUserOut(id=user.id, email=user.email, name=user.name)
