"""Account rules: sign up, sign in, profile, AI consent and deletion."""

from collections.abc import Callable
from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import delete, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.accounts.models import ConsentEvent, LoginAttempt, Profile, User
from app.accounts.schemas import ProfileResponse, RegisterRequest, UpdateProfileRequest
from app.accounts.sessions import SessionTokens, start_session
from app.core.errors import AppError
from app.core.security import hash_password, sha256, verify_password
from app.infrastructure.database import anonymous_session, owner_session

MAX_LOGIN_ATTEMPTS = 5
LOGIN_WINDOW = timedelta(minutes=15)

EXTERNAL_AI = "external_ai"
CONSENT_POLICY_VERSION = "2026-12-28"  # Change this when the consent text changes.


def register(
    request: RegisterRequest, prepare: Callable[[Session, UUID], None] | None = None
) -> tuple[ProfileResponse, SessionTokens]:
    """ "prepare" adds more to the new account. If it fails, there is no account."""
    password_hash = hash_password(request.password.get_secret_value())
    user = User(id=uuid4(), email=request.email, password_hash=password_hash)
    with owner_session(user.id) as db:
        db.add(user)
        try:
            db.flush()
        except IntegrityError:
            raise AppError(
                409, "EMAIL_IN_USE", "An account with this email already exists."
            ) from None
        db.add(Profile(owner_id=user.id, display_name=request.display_name))
        db.flush()
        if prepare:
            prepare(db, user.id)
        return _load_profile(db, user.id), start_session(db, user.id)


def log_in(email: str, password: str) -> tuple[ProfileResponse, SessionTokens]:
    user = _check_password(email, password, "Email or password is incorrect.")
    with owner_session(user.id) as db:
        return _load_profile(db, user.id), start_session(db, user.id)


def get_profile(user_id: UUID) -> ProfileResponse:
    with owner_session(user_id) as db:
        return _load_profile(db, user_id)


def update_profile(user_id: UUID, request: UpdateProfileRequest) -> ProfileResponse:
    changes = request.model_dump(exclude_unset=True, exclude={"expected_revision"})
    consent = changes.pop("external_ai_consent", None)
    with owner_session(user_id) as db:
        # Lock the row, so two changes at the same moment cannot overwrite each other.
        profile = db.scalar(select(Profile).where(Profile.owner_id == user_id).with_for_update())
        if profile is None:
            raise _signed_out()
        if profile.revision != request.expected_revision:
            raise AppError(
                409, "VERSION_CONFLICT", "Your profile was changed elsewhere. Reload and try again."
            )
        for name, value in changes.items():
            setattr(profile, name, value)
        if consent is not None and consent != _has_consent(db, user_id):
            db.add(
                ConsentEvent(
                    owner_id=user_id,
                    consent_kind=EXTERNAL_AI,
                    granted=consent,
                    policy_version=CONSENT_POLICY_VERSION,
                )
            )
        profile.revision += 1
        db.flush()
        return _load_profile(db, user_id)


def delete_account(user_id: UUID, password: str) -> None:
    """Delete the user. The database deletes everything they own with them."""
    email = get_profile(user_id).email
    _check_password(email, password, "Password is incorrect.", status=403)
    with owner_session(user_id) as db:
        db.execute(delete(User).where(User.id == user_id))


def _check_password(email: str, password: str, message: str, status: int = 401) -> User:
    # Count the attempt before checking it, so parallel guesses cannot slip through.
    too_many = "Too many attempts. Please wait a few minutes and try again."
    count_attempt(email, MAX_LOGIN_ATTEMPTS, LOGIN_WINDOW, too_many)
    with anonymous_session() as db:
        user = db.scalar(select(User).where(User.email == email))
    if not verify_password(password, user.password_hash if user else None):
        raise AppError(status, "INVALID_CREDENTIALS", message)
    with anonymous_session() as db:
        db.execute(delete(LoginAttempt).where(LoginAttempt.email_hash == sha256(email)))
    return user


def count_attempt(key: str, most: int, window: timedelta, message: str) -> None:
    """Raises an error if this happened too often. "key" is an email or another name."""
    with anonymous_session() as db:
        attempts, retry_after = db.execute(
            text("""
                INSERT INTO login_attempts AS a (email_hash, attempts, window_started_at)
                VALUES (:email_hash, 1, now())
                ON CONFLICT (email_hash) DO UPDATE SET
                    attempts = CASE WHEN a.window_started_at <= now() - :window
                        THEN 1 ELSE a.attempts + 1 END,
                    window_started_at = CASE WHEN a.window_started_at <= now() - :window
                        THEN now() ELSE a.window_started_at END
                RETURNING attempts,
                    ceil(extract(epoch FROM window_started_at + :window - now()))::int
            """),
            {"email_hash": sha256(key), "window": window},
        ).one()
    if attempts > most:
        raise AppError(429, "TOO_MANY_ATTEMPTS", message, retry_after=max(retry_after, 1))


def _load_profile(db: Session, user_id: UUID) -> ProfileResponse:
    row = db.execute(
        select(User.email, Profile)
        .join(Profile, Profile.owner_id == User.id)
        .where(User.id == user_id)
    ).one_or_none()
    if row is None:  # The account was deleted a moment ago.
        raise _signed_out()
    email, profile = row
    return ProfileResponse(
        id=user_id,
        email=email,
        display_name=profile.display_name,
        proficiency=profile.proficiency,
        interests=profile.interests,
        external_ai_consent=_has_consent(db, user_id),
        memory_enabled=profile.memory_enabled,
        revision=profile.revision,
    )


def has_ai_consent(user_id: UUID) -> bool:
    with owner_session(user_id) as db:
        return _has_consent(db, user_id)


def get_level(user_id: UUID) -> str:
    """How much the user knows about machine learning. AI answers use it."""
    with owner_session(user_id) as db:
        level = db.scalar(select(Profile.proficiency).where(Profile.owner_id == user_id))
    return level or "intermediate"


def _has_consent(db: Session, user_id: UUID) -> bool:
    latest = db.scalar(
        select(ConsentEvent.granted)
        .where(ConsentEvent.owner_id == user_id, ConsentEvent.consent_kind == EXTERNAL_AI)
        .order_by(ConsentEvent.id.desc())
        .limit(1)
    )
    return bool(latest)  # No choice yet means no consent.


def _signed_out() -> AppError:
    return AppError(401, "NOT_SIGNED_IN", "Please sign in.")
