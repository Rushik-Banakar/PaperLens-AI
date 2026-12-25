"""Password hashing and login tokens."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from threading import BoundedSemaphore
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_auth_settings

ACCESS_TOKEN_LIFETIME = timedelta(minutes=15)
_JWT_ALGORITHM = "HS256"
_JWT_ISSUER = "paperlens"

# Each hash uses about 19 MB of memory, so only a few may run at the same time.
_hasher = PasswordHasher(time_cost=2, memory_cost=19 * 1024, parallelism=1)
_hashing_slots = BoundedSemaphore(4)
_UNKNOWN_USER_HASH = _hasher.hash(secrets.token_urlsafe())


def hash_password(password: str) -> str:
    with _hashing_slots:
        return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    """Check a password. Pass None for an unknown user: it takes the same time to fail."""
    with _hashing_slots:
        try:
            _hasher.verify(password_hash or _UNKNOWN_USER_HASH, password)
        except (VerificationError, InvalidHashError):
            return False
    return password_hash is not None


def create_access_token(user_id: UUID, session_id: UUID) -> str:
    now = datetime.now(UTC)
    claims = {
        "iss": _JWT_ISSUER,
        "sub": str(user_id),
        "sid": str(session_id),
        "iat": now,
        "exp": now + ACCESS_TOKEN_LIFETIME,
    }
    secret = get_auth_settings().jwt_secret.get_secret_value()
    return jwt.encode(claims, secret, algorithm=_JWT_ALGORITHM)


def read_access_token(token: str) -> tuple[UUID, UUID] | None:
    """Return (user_id, session_id), or None if the token is invalid or expired."""
    try:
        claims = jwt.decode(
            token,
            get_auth_settings().jwt_secret.get_secret_value(),
            algorithms=[_JWT_ALGORITHM],
            issuer=_JWT_ISSUER,
            options={"require": ["exp", "iss", "sub", "sid"]},
        )
        return UUID(claims["sub"]), UUID(claims["sid"])
    except (jwt.InvalidTokenError, ValueError):
        return None


def create_refresh_token(user_id: UUID) -> str:
    # The user ID tells the database whose rows to open; the random part is the secret.
    return f"{user_id}.{secrets.token_urlsafe(32)}"


def read_refresh_token_owner(token: str) -> UUID | None:
    try:
        return UUID(token.split(".", 1)[0])
    except ValueError:
        return None


def sha256(value: str) -> bytes:
    return hashlib.sha256(value.encode()).digest()
