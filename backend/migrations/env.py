"""Tells Alembic how to connect and which tables the application expects."""

from alembic import context
from sqlalchemy import create_engine

from app.accounts import models as accounts_models  # noqa: F401  (registers the tables on Base)
from app.ai import models as ai_models  # noqa: F401
from app.chat import models as chat_models  # noqa: F401
from app.comparisons import models as comparisons_models  # noqa: F401
from app.concepts import models as concepts_models  # noqa: F401
from app.core.config import get_database_settings
from app.equations import models as equations_models  # noqa: F401
from app.figures import models as figures_models  # noqa: F401
from app.graph import models as graph_models  # noqa: F401
from app.guides import models as guides_models  # noqa: F401
from app.infrastructure.database import Base
from app.memory import models as memory_models  # noqa: F401
from app.notes import models as notes_models  # noqa: F401
from app.papers import models as papers_models  # noqa: F401
from app.search import models as search_models  # noqa: F401
from app.summaries import models as summaries_models  # noqa: F401

settings = get_database_settings()
engine = create_engine(settings.database_url, connect_args=settings.connect_args)

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()

engine.dispose()
