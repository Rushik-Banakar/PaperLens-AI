"""Guest accounts for the online demo.

One account, with a fixed ID, holds the demo papers and what the AI already wrote about them.
Every visitor gets an own account with a copy of it, so nobody sees the questions or notes of
others. PDFs and pictures are large, so they are not copied but read from the demo account.
"""

import hashlib
import hmac
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.accounts.models import ConsentEvent, LoginAttempt, Profile, User
from app.accounts.schemas import ProfileResponse
from app.accounts.service import (
    CONSENT_POLICY_VERSION,
    EXTERNAL_AI,
    count_attempt,
    get_profile,
)
from app.accounts.sessions import SessionTokens, start_session
from app.core.config import get_auth_settings, get_demo_settings
from app.core.errors import AppError
from app.demo.tables import DEMO_ID, TABLES, columns_of, values_for_copy
from app.infrastructure.database import anonymous_session, owner_session
from app.papers.models import Block, BlockPicture, Paper, PaperFile

GUEST_EMAIL = "guest-{}@demo.invalid"  # ".invalid" can never be a real address.
LIFETIME = timedelta(days=1)
STARTS_PER_VISITOR = 3  # A day.
STARTS_PER_DAY = 60  # All visitors together. Protects the small free database.

logger = logging.getLogger(__name__)


def start(visitor: str) -> tuple[ProfileResponse, SessionTokens]:
    """A new guest account with its own copy of the demo."""
    if not get_demo_settings().demo_mode:
        raise AppError(404, "NO_DEMO", "This server does not offer a demo.")
    message = "Too many demos were started today. Please try again tomorrow."
    count_attempt(_visitor_key(visitor), STARTS_PER_VISITOR, LIFETIME, message)
    count_attempt("demo:all", STARTS_PER_DAY, LIFETIME, message)
    _delete_old_guests()

    guest = uuid4()
    with owner_session(guest) as db:
        # "!" is not a password hash, so nobody can sign in with a password.
        db.add(User(id=guest, email=GUEST_EMAIL.format(guest.hex), password_hash="!"))
        db.flush()
        db.add(Profile(owner_id=guest, display_name="Guest", proficiency="intermediate"))
        # The button that starts the demo says that questions go to an outside AI service.
        db.add(
            ConsentEvent(
                owner_id=guest,
                consent_kind=EXTERNAL_AI,
                granted=True,
                policy_version=CONSENT_POLICY_VERSION,
            )
        )
        db.flush()
        _copy_demo(db, guest)
        tokens = start_session(db, guest)
    return get_profile(guest), tokens


def demo_pdf(content_hash: bytes) -> bytes | None:
    with _demo_session() as db:
        return db.scalar(
            select(PaperFile.content)
            .join(Paper, Paper.id == PaperFile.paper_id)
            .where(Paper.owner_id == DEMO_ID, Paper.content_hash == content_hash)
        )


def demo_picture(content_hash: bytes, position: int) -> bytes | None:
    with _demo_session() as db:
        return db.scalar(
            select(BlockPicture.png)
            .join(Block, Block.id == BlockPicture.block_id)
            .join(Paper, Paper.id == Block.paper_id)
            .where(
                Paper.owner_id == DEMO_ID,
                Paper.content_hash == content_hash,
                Block.position == position,
            )
        )


@contextmanager
def _demo_session() -> Iterator[Session]:
    with anonymous_session() as db:
        _open_demo(db)
        yield db


def _open_demo(db: Session) -> None:
    """Until the end of this transaction, the rows of the demo account can be read."""
    db.execute(text("SELECT set_config('app.read_demo', 'on', true)"))


def _copy_demo(db: Session, guest: UUID) -> None:
    _open_demo(db)
    papers = db.scalars(select(Paper.id).where(Paper.owner_id == DEMO_ID)).all()
    if not papers:
        raise AppError(503, "DEMO_NOT_READY", "The demo is not ready yet. Please try again later.")
    for name, changes in TABLES.items():
        values = ", ".join(values_for_copy(name, guest, papers, changes))
        db.execute(
            text(
                f"INSERT INTO {name} ({', '.join(columns_of(name))}) "
                f"SELECT {values} FROM {name} WHERE owner_id = '{DEMO_ID}'"
            )
        )


def _delete_old_guests() -> None:
    with anonymous_session() as db:
        db.execute(
            delete(LoginAttempt).where(LoginAttempt.window_started_at < func.now() - LIFETIME)
        )
        old = db.scalars(
            select(User.id)
            .where(
                User.email.like(GUEST_EMAIL.format("%")),
                User.created_at < func.now() - LIFETIME,
            )
            .limit(20)
        ).all()
    for guest in old:
        with owner_session(guest) as db:
            db.execute(delete(User).where(User.id == guest))
    if old:
        logger.info("Deleted %d old guests", len(old))


def _visitor_key(address: str) -> str:
    """The database never holds the address of a visitor, only a keyed hash of it."""
    secret = get_auth_settings().jwt_secret.get_secret_value().encode()
    return "demo:" + hmac.new(secret, address.encode(), hashlib.sha256).hexdigest()
