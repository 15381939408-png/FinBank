from __future__ import annotations

from datetime import UTC, datetime

from fastapi import Cookie, Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from finbank.database import get_db
from finbank.errors import AppError
from finbank.models import User, UserSession
from finbank.security import token_hash


def get_current_session(
    finbank_session: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
) -> UserSession:
    if not finbank_session:
        raise AppError("AUTH_REQUIRED", "Authentication is required", 401)
    session = db.scalar(
        select(UserSession).where(UserSession.token_hash == token_hash(finbank_session))
    )
    if not session or session.expires_at <= datetime.now(UTC).replace(tzinfo=None):
        raise AppError("SESSION_EXPIRED", "Session is missing or expired", 401)
    return session


def get_current_user(
    session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> User:
    user = db.get(User, session.user_id)
    if not user or user.status != "ACTIVE":
        raise AppError("USER_INACTIVE", "User is not active", 403)
    return user


def require_csrf(
    x_csrf_token: str | None = Header(default=None),
    session: UserSession = Depends(get_current_session),
) -> None:
    if not x_csrf_token or token_hash(x_csrf_token) != session.csrf_hash:
        raise AppError("CSRF_INVALID", "CSRF token is missing or invalid", 403)
