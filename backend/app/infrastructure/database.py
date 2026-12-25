"""Database connection shared by the whole application."""

import logging
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@lru_cache
def get_engine() -> Engine:
    """Create one engine (a pool of reusable connections) for the process."""
    return create_engine(
        get_settings().database_url,
        pool_pre_ping=True,  # Replace connections that died, e.g. after a DB restart.
        pool_timeout=3,
        connect_args={"connect_timeout": 3},
    )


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
