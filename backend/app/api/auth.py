"""Local accounts and revocable opaque sessions for the private pilot."""
import hashlib
import secrets
import time
from threading import Lock
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Depends, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import delete, select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import NexusException
from app.dependencies import get_db
from app.models import LoginSession, User

router = APIRouter(prefix="/auth", tags=["Identity"])
Database = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False)
hasher = PasswordHasher()
_dummy_hash = hasher.hash(secrets.token_urlsafe())
SESSION_SECONDS = 12 * 60 * 60
_attempts: dict[str, tuple[float, int]] = {}
_lock = Lock()
_registration = Lock()


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(pattern=r"^[A-Za-z0-9_.-]{3,64}$")
    password: SecretStr = Field(min_length=15, max_length=256)


class Registration(Credentials):
    invite: SecretStr | None = None


class Profile(BaseModel):
    id: str
    username: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = SESSION_SECONDS


def limit_attempts(request: Request):
    host = request.client.host if request.client else "unknown"
    now = time.monotonic()
    with _lock:
        for key, (until, _) in list(_attempts.items()):
            if until <= now:
                del _attempts[key]
        until, count = _attempts.get(host, (now + 60, 0))
        if count >= 15:
            raise NexusException("RATE_LIMIT", "Too many attempts. Retry in a minute.", 429)
        _attempts[host] = until, count + 1


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def require_session(
    db: Database,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> LoginSession:
    session = db.get(LoginSession, token_digest(credentials.credentials)) if credentials else None
    if not session or session.expires_at <= time.time():
        raise NexusException("UNAUTHORIZED", "Sign in to continue.", 401)
    return session


Identity = Annotated[LoginSession, Depends(require_session)]


@router.post("/register", status_code=201, response_model=Profile,
             dependencies=[Depends(limit_attempts)])
def register(credentials: Registration, db: Database):
    from app.core.config import settings
    required = settings.BETA_INVITE_CODE
    if required:
        actual = credentials.invite.get_secret_value() if credentials.invite else ""
        if not secrets.compare_digest(actual.encode(), required.get_secret_value().encode()):
            raise NexusException("INVITE_REQUIRED", "A valid beta invitation is required.", 403)
    elif settings.ENVIRONMENT in {"production", "beta"}:
        raise NexusException("REGISTRATION_CLOSED", "Registration is closed.", 403)
    # One API worker. Check capacity and commit under a single lock.
    with _registration:
        if settings.HOSTED_PREVIEW and db.scalar(select(func.count(User.id))) >= settings.BETA_ACCOUNTS:
            raise NexusException("BETA_FULL", "This beta is at capacity. Contact the organizer.", 403)
        return create_account(credentials, db)


def create_account(credentials, db):
    user = User(username=credentials.username.lower(),
                password_hash=hasher.hash(credentials.password.get_secret_value()))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise NexusException("NAME_UNAVAILABLE", "Username unavailable.", 409) from exc
    return user


@router.post("/login", response_model=Token, dependencies=[Depends(limit_attempts)])
def login(credentials: Credentials, db: Database, response: Response):
    user = db.scalar(select(User).where(User.username == credentials.username.lower()))
    try:
        hasher.verify(user.password_hash if user else _dummy_hash,
                      credentials.password.get_secret_value())
    except (InvalidHashError, VerificationError):
        raise NexusException("INVALID_LOGIN", "Invalid username or password.", 401) from None
    if not user:
        raise NexusException("INVALID_LOGIN", "Invalid username or password.", 401)
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    db.execute(delete(LoginSession).where(LoginSession.expires_at <= now))
    db.add(LoginSession(digest=token_digest(token), user_id=user.id, expires_at=now + SESSION_SECONDS))
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return Token(access_token=token)


@router.get("/mode")
def mode():
    from app.core.config import settings
    return {"preview": settings.HOSTED_PREVIEW}


@router.get("/me", response_model=Profile)
def me(db: Database, identity: Identity):
    return db.get(User, identity.user_id)


@router.post("/logout", status_code=204)
def logout(db: Database, identity: Identity):
    from app.services.github import forget
    forget(identity.digest)
    db.delete(identity)
    db.commit()


@router.post("/logout-all", status_code=204)
def logout_all(db: Database, identity: Identity):
    from app.services.github import forget
    revoked = db.scalars(delete(LoginSession).where(
        LoginSession.user_id == identity.user_id).returning(LoginSession.digest)).all()
    db.commit()
    for digest in revoked:
        forget(digest)


@router.get("/usage")
def usage_summary(db: Database, identity: Identity):
    from app.services.budget import usage
    return usage(db, identity.user_id)
