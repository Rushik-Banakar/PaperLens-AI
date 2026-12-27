"""What belongs to the demo account, and how to copy it to another account."""

import hashlib
from collections.abc import Iterable
from uuid import UUID

from sqlalchemy.dialects.postgresql import JSONB

from app.chat import models as chat_models  # noqa: F401  (registers the tables on Base)
from app.comparisons import models as comparisons_models  # noqa: F401
from app.concepts import models as concepts_models  # noqa: F401
from app.equations import models as equations_models  # noqa: F401
from app.figures import models as figures_models  # noqa: F401
from app.graph import models as graph_models  # noqa: F401
from app.guides import models as guides_models  # noqa: F401
from app.infrastructure.database import Base
from app.papers import models as papers_models  # noqa: F401
from app.search import models as search_models  # noqa: F401
from app.summaries import models as summaries_models  # noqa: F401

DEMO_ID = UUID("00000000-0000-4000-8000-00000000de30")  # Also in migration 0012.

# In an order in which every row finds the row it refers to. The values are what a copy for a
# guest gets instead of the original value.
TABLES: dict[str, dict[str, str]] = {
    "papers": {"last_read_at": "NULL", "read_position": "0", "read_percent": "0"},
    "blocks": {},
    "block_pictures": {"png": "''::bytea"},  # Empty means: look in the demo account.
    "passages": {},
    "explanations": {},
    "summaries": {},
    "equation_parts": {},
    "figure_analyses": {},
    "figure_questions": {},
    "paper_concepts": {},
    "code_parts": {},
    "conversations": {},
    "turns": {},
    "comparisons": {},
    "comparison_papers": {},
    "comparison_questions": {},
}


def columns_of(name: str) -> list[str]:
    """Without the columns that the database fills in itself."""
    columns = Base.metadata.tables[name].columns
    return [c.name for c in columns if c.computed is None and c.identity is None]


def values_for_copy(
    name: str, owner: UUID, papers: Iterable[UUID], changes: dict[str, str]
) -> list[str]:
    """SQL for each column of "columns_of". The copy gets a new owner and new IDs.

    The new IDs are calculated from the old ones, so the rows of a copy still fit together. All
    values in this SQL are our own names and UUIDs, never text from a user.
    """
    values = []
    for column in columns_of(name):
        if column in changes:
            values.append(changes[column])
        elif column == "owner_id":
            values.append(f"'{owner}'::uuid")
        elif column == "id" or (column.endswith("_id") and column != "arxiv_id"):
            values.append(f"md5('{owner}' || {column}::text)::uuid")
        elif isinstance(Base.metadata.tables[name].columns[column].type, JSONB):
            # Saved answers link to papers.
            value = f"{column}::text"
            for paper in papers:
                value = f"replace({value}, '{paper}', '{copied_id(owner, paper)}')"
            values.append(f"({value})::jsonb")
        else:
            values.append(column)
    return values


def copied_id(owner: UUID, old: UUID) -> UUID:
    """The same as md5() in the SQL above."""
    return UUID(hashlib.md5(f"{owner}{old}".encode()).hexdigest())
