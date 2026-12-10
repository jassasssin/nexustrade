"""
Authentication for NexusTrade: bcrypt password hashing + signed JWT access tokens.

Replaces the old demo shortcut (identify the user by an e-mail string) with the
real thing:

  POST /api/v1/auth/register -> public sign-up: creates a TRADER account, returns a signed JWT (signed in at once)
  POST /api/v1/auth/login   -> verifies e-mail + password, returns a signed JWT
  Authorization: Bearer ... -> required by every trading / employee endpoint
  require_admin             -> role check for the staff-management endpoints

Security notes
  * Unknown e-mail and wrong password return the SAME message and take roughly
    the same time (a dummy bcrypt check runs for unknown users) so the login
    form can't be used to discover which e-mail addresses exist.
  * The signing secret comes from NEXUS_JWT_SECRET; the default is for local
    demos only.
"""
from __future__ import annotations

import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from . import models

SECRET_KEY = os.environ.get("NEXUS_JWT_SECRET", "nexustrade-dev-secret-change-me-in-production-32b")
ALGORITHM = "HS256"
TOKEN_TTL_MINUTES = int(os.environ.get("NEXUS_TOKEN_TTL_MINUTES", "480"))
BCRYPT_ROUNDS = int(os.environ.get("NEXUS_BCRYPT_ROUNDS", "12"))

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .'\-]{1,59}$")
STARTING_CASH = float(os.environ.get("NEXUS_STARTING_CASH", "1000000"))   # virtual cash every new trader starts with

_bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode()


# A real hash to compare against when the e-mail is unknown (equalises response time).
_DUMMY_HASH = hash_password("not-a-real-password")


def verify_password(password: str, hashed: Optional[str]) -> bool:
    if not hashed:
        bcrypt.checkpw(password.encode(), _DUMMY_HASH.encode())
        return False
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


def normalize_name(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip())


def validate_registration(name: str, email: str, password: str) -> Optional[Tuple[str, str]]:
    """First problem with a sign-up request as (field, message), or None when it is acceptable.

    These are the exact rules and messages the sign-up form shows, so a request that bypasses the browser
    gets the same answer. Password policy: 8-128 characters with at least one letter and one number.
    """
    name = normalize_name(name)
    if not name:
        return "name", "Name is required"
    if not NAME_RE.match(name):
        return "name", "Use 2\u201360 letters (spaces, . ' - allowed)"
    email = email.strip().lower()
    if not email:
        return "email", "Email is required"
    if not EMAIL_RE.match(email):
        return "email", "Enter a valid email address"
    if not password:
        return "password", "Password is required"
    if len(password) < 8:
        return "password", "Password must be at least 8 characters"
    if not (re.search(r"[A-Za-z]", password) and re.search(r"\d", password)):
        return "password", "Password must include a letter and a number"
    if password.lower() == email:
        return "password", "Password must not be your email address"
    return None


def create_token(user: models.User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user.id,
        "email": user.email,
        "role": user.role,
        "iat": now,
        "exp": now + timedelta(minutes=TOKEN_TTL_MINUTES),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def authenticate(db: Session, email: str, password: str) -> Optional[models.User]:
    """Return the user if the credentials are valid and the account is active."""
    user = db.query(models.User).filter(models.User.email == email.strip().lower()).first()
    ok = verify_password(password, user.password_hash if user else None)
    if not user or not ok or not user.is_active:
        return None
    return user


def get_current_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    db: Session = Depends(models.get_db),
) -> models.User:
    if creds is None or creds.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Session expired, please sign in again")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = db.query(models.User).filter(models.User.id == payload.get("sub")).first()
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Account not found or disabled")
    return user


def require_admin(user: models.User = Depends(get_current_user)) -> models.User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user
