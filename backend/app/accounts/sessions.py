"""Login sessions.

A session gives the browser two cookies:
- an access token, valid for 15 minutes and sent with every request;
- a refresh token, valid for 30 days and used once to get a new pair.

If a used refresh token appears again, somebody may have copied it, so the whole
session is ended.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.accounts.models import RefreshToken
from app.core.security import (
    create_access_token,
    create_refresh_token,
    read_access_token,
    read_refresh_token_owner,
    sha256,
)
from app.infrastructure.database import owner_session

REFRESH_TOKEN_LIFETIME = timedelta(days=30)
# Two open tabs may refresh at the same moment. That is not theft.
REUSE_GRACE_PERIOD = timedelta(seconds=10)


@dataclass(frozen=True)
class SessionTokens:
    access_token: str
    refresh_token: str


@dataclass(frozen=True)
class CurrentUser:
    id: UUID
    session_id: UUID


def start_session(db: Session, user_id: UUID) -> SessionTokens:
    db.execute(delete(RefreshToken).where(RefreshToken.expires_at <= datetime.now(UTC)))
    return _issue_tokens(db, user_id, session_id=uuid4())


def find_current_user(access_token: str | None) -> CurrentUser | None:
    """Check the token and that its session has not been signed out."""
    identity = read_access_token(access_token) if access_token else None
    if identity is None:
        return None
    user_id, session_id = identity
    with owner_session(user_id) as db:
        active_token = db.scalar(
            select(RefreshToken.id)
            .where(
                RefreshToken.session_id == session_id,
                RefreshToken.revoked_at.is_(None),
                RefreshToken.rotated_at.is_(None),
                RefreshToken.expires_at > datetime.now(UTC),
            )
            .limit(1)
        )
    return CurrentUser(user_id, session_id) if active_token else None


def renew_session(refresh_token: str | None) -> SessionTokens | None:
    """Swap a refresh token for a new pair, or return None if it is not valid."""
    user_id = read_refresh_token_owner(refresh_token) if refresh_token else None
    if user_id is None:
        return None
    now = datetime.now(UTC)
    with owner_session(user_id) as db:
        token = _lock_token(db, refresh_token)
        if token is None or token.revoked_at or token.expires_at <= now:
            return None
        if token.rotated_at and token.rotated_at < now - REUSE_GRACE_PERIOD:
            _revoke_session(db, token.session_id)
            return None
        token.rotated_at = token.rotated_at or now
        return _issue_tokens(db, user_id, token.session_id)


def end_session(refresh_token: str | None) -> None:
    user_id = read_refresh_token_owner(refresh_token) if refresh_token else None
    if user_id is None:
        return
    with owner_session(user_id) as db:
        token = _lock_token(db, refresh_token)
        if token is not None:
            _revoke_session(db, token.session_id)


def _issue_tokens(db: Session, user_id: UUID, session_id: UUID) -> SessionTokens:
    refresh_token = create_refresh_token(user_id)
    db.add(
        RefreshToken(
            owner_id=user_id,
            session_id=session_id,
            token_hash=sha256(refresh_token),  # The database never holds the real token.
            expires_at=datetime.now(UTC) + REFRESH_TOKEN_LIFETIME,
        )
    )
    return SessionTokens(create_access_token(user_id, session_id), refresh_token)


def _lock_token(db: Session, refresh_token: str) -> RefreshToken | None:
    # The lock makes signing out and refreshing at the same moment happen in turn.
    return db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == sha256(refresh_token))
        .with_for_update()
    )


def _revoke_session(db: Session, session_id: UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.session_id == session_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
