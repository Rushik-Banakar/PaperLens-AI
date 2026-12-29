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

from app.accounts import service as accounts_service
from app.accounts.models import ConsentEvent, LoginAttempt, Profile, User
from app.accounts.schemas import ProfileResponse, RegisterRequest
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
# A day, for one internet connection. A whole office can share one, so this only stops robots.
STARTS_PER_CONNECTION = 30
SIGN_UPS_PER_CONNECTION = 5
# The free database has 500 MB. A new guest always gets in: when it is full, the oldest guest
# makes room. Accounts stay until their owner deletes them. The rest is for papers that people add.
MAX_GUESTS = 50
MAX_ACCOUNTS = 60
MB = 1_000_000
DATABASE_SIZE = 480 * MB
SIZE_PER_PERSON = 2.2 * MB
SIZE_PER_PAPER = 4 * MB

logger = logging.getLogger(__name__)


def start(visitor: str) -> tuple[ProfileResponse, SessionTokens]:
    """A new guest account with its own copy of the demo."""
    if not get_demo_settings().demo_mode:
        raise AppError(404, "NO_DEMO", "This server does not offer a demo.")
    message = (
        "Too many demos were started from this internet connection today. "
        "Please try again tomorrow, or with another connection."
    )
    count_visitor("demo", visitor, STARTS_PER_CONNECTION, message)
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


def register(request: RegisterRequest, visitor: str) -> tuple[ProfileResponse, SessionTokens]:
    """A real account online. It starts with the demo papers, so there is something to try."""
    message = "Too many accounts were made from this internet connection today."
    count_visitor("account", visitor, SIGN_UPS_PER_CONNECTION, message)
    with anonymous_session() as db:
        accounts, _ = _count_people(db)
    if accounts >= MAX_ACCOUNTS:
        raise AppError(
            503,
            "ACCOUNTS_FULL",
            "The free server has no room for more accounts. You can still look around as a guest.",
        )
    return accounts_service.register(request, prepare=_copy_demo)


def count_visitor(purpose: str, visitor: str, most: int, message: str) -> None:
    """Raises an error if this connection did this too often today."""
    count_attempt(_visitor_key(purpose, visitor), most, LIFETIME, message)


def is_guest(db: Session, user_id: UUID) -> bool:
    email = db.scalar(select(User.email).where(User.id == user_id))
    return email is not None and email.endswith(GUEST_EMAIL.format(""))


def check_room() -> None:
    """Is there room for one more paper, and still for everybody who may come later?"""
    _delete_old_guests()
    with anonymous_session() as db:
        used = db.scalar(select(func.pg_database_size(func.current_database())))
        accounts, guests = _count_people(db)
    people = max(0, MAX_ACCOUNTS - accounts) + max(0, MAX_GUESTS - guests)
    if used + people * SIZE_PER_PERSON + SIZE_PER_PAPER > DATABASE_SIZE:
        raise AppError(
            503,
            "NO_ROOM",
            "The free server has no room for more papers right now. "
            "Papers of guests are deleted after a day, so please try again tomorrow.",
        )


def _count_people(db: Session) -> tuple[int, int]:
    """Accounts and guests, without the account that holds the demo papers."""
    guest = User.email.like(GUEST_EMAIL.format("%"))
    row = db.execute(
        select(func.count().filter(~guest), func.count().filter(guest)).where(User.id != DEMO_ID)
    ).one()
    return row[0], row[1]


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
        guests = db.execute(
            select(User.id, User.created_at < func.now() - LIFETIME)
            .where(User.email.like(GUEST_EMAIL.format("%")))
            .order_by(User.created_at.desc())
        ).all()
    # The oldest ones, and never many at once, so that nobody waits long.
    old = [
        guest
        for place, (guest, is_old) in enumerate(guests, start=1)
        if is_old or place >= MAX_GUESTS
    ][-20:]
    for guest in old:
        with owner_session(guest) as db:
            db.execute(delete(User).where(User.id == guest))
    if old:
        logger.info("Deleted %d old guests", len(old))


def _visitor_key(purpose: str, address: str) -> str:
    """The database never holds the address of a visitor, only a keyed hash of it."""
    secret = get_auth_settings().jwt_secret.get_secret_value().encode()
    return f"{purpose}:" + hmac.new(secret, address.encode(), hashlib.sha256).hexdigest()
