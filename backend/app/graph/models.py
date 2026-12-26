"""Database tables for the concept graph."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.accounts.models import User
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


class ConceptStatus(Base):
    """How well the user knows a concept. Only the user's own choice changes it.

    It belongs to the user and not to a paper, so it stays when a paper is deleted.
    """

    __tablename__ = "concept_statuses"
    __table_args__ = (
        CheckConstraint("status IN ('learning', 'understood')", name="ck_concept_statuses_status"),
    )

    owner_id: Mapped[UUID] = mapped_column(
        ForeignKey(User.id, ondelete="CASCADE"), primary_key=True
    )
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    status: Mapped[str] = mapped_column(Text)  # There is no row for "unknown".
    changed_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
