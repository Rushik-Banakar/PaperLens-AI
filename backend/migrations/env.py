"""Tells Alembic how to connect and which tables the application expects."""

from alembic import context
from sqlalchemy import create_engine

from app.accounts import models  # noqa: F401  (registers the tables on Base)
from app.core.config import get_database_settings
from app.infrastructure.database import Base

engine = create_engine(get_database_settings().database_url)

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()

engine.dispose()
