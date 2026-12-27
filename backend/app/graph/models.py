"""Database tables for the concept graph."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKeyConstraint, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base
from app.papers import models as papers_models  # noqa: F401  (this table refers to "papers")

Timestamp = DateTime(timezone=True)


class PaperConcepts(Base):
    """What one paper adds to the graph of its owner."""

    __tablename__ = "paper_concepts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_id", "paper_id"],
            ["papers.owner_id", "papers.id"],
            name="fk_paper_concepts_paper",
            ondelete="CASCADE",
        ),
    )

    paper_id: Mapped[UUID] = mapped_column(primary_key=True)
    owner_id: Mapped[UUID]
    version: Mapped[int]  # Of the word list and the code that finds the concepts.
    concepts: Mapped[list[dict]] = mapped_column(JSONB)  # "Mention" in finder.py.

    # Empty until the user lets the AI look for connections in this paper.
    links: Mapped[list[dict] | None] = mapped_column(JSONB(none_as_null=True))
    model: Mapped[str | None] = mapped_column(Text)
    linked_at: Mapped[datetime | None] = mapped_column(Timestamp)
