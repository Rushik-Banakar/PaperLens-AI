"""Database connections and sessions shared by the whole application."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from uuid import UUID

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session

from app.core.config import get_database_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Parent class of all database tables."""


@lru_cache
def get_engine() -> Engine:
    """Create one engine (a pool of reusable connections) for the process."""
    settings = get_database_settings()
    engine = create_engine(
        settings.database_url,
        pool_pre_ping=True,  # Replace connections that died, e.g. after a DB restart.
        pool_timeout=3,
        connect_args=settings.connect_args,
        hide_parameters=True,  # Keep personal data out of error messages.
    )
    event.listen(engine, "checkin", _forget_owner)
    return engine


def _forget_owner(connection, _record) -> None:
    """Make sure a reused connection never remembers the previous user."""
    if connection is None:
        return
    # The order matters: a rollback after RESET would undo the RESET (see ADR-018).
    connection.rollback()
    with connection.cursor() as cursor:
        cursor.execute("RESET app.owner_id")
    connection.commit()


@contextmanager
def owner_session(owner_id: UUID) -> Iterator[Session]:
    """Open a transaction that can only see and change rows of this user."""
    with Session(get_engine(), expire_on_commit=False) as session, session.begin():
        # "true" limits the setting to this transaction.
        session.execute(
            text("SELECT set_config('app.owner_id', :owner_id, true)"),
            {"owner_id": str(owner_id)},
        )
        yield session


@contextmanager
def anonymous_session() -> Iterator[Session]:
    """Open a transaction before we know the user. Private rows are not visible."""
    with Session(get_engine(), expire_on_commit=False) as session, session.begin():
        yield session


def is_database_available() -> bool:
    """Return True if the database answers a simple query."""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError as error:
        # Log only the error type: the full message can contain connection details.
        logger.warning("Database check failed: %s", type(error).__name__)
        return False
