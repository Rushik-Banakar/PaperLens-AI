"""Database tables for explanations."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Index, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base
from app.papers import models as papers_models  # noqa: F401  (these tables refer to "papers")

Timestamp = DateTime(timezone=True)


class Explanation(Base):
    """An AI explanation of one term, saved so that it is only generated once."""

    __tablename__ = "explanations"
    __table_args__ = (
        CheckConstraint(
            "depth IN ('beginner', 'intermediate', 'advanced')", name="ck_explanations_depth"
        ),
        ForeignKeyConstraint(
            ["owner_id", "paper_id"],
            ["papers.owner_id", "papers.id"],
            name="fk_explanations_paper",
            ondelete="CASCADE",
        ),
        Index(
            "uq_explanations_current",
            "owner_id",
            "paper_id",
            "term_key",
            "depth",
            "version",
            unique=True,
            postgresql_where=text("reported_at IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID]
    paper_id: Mapped[UUID]
    term: Mapped[str] = mapped_column(Text)
    term_key: Mapped[str] = mapped_column(Text)
    depth: Mapped[str] = mapped_column(Text)
    version: Mapped[int]  # Of the prompt. A better prompt makes new explanations.

    definition: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text)  # In this paper. Empty if the paper does not say.
    example: Mapped[str] = mapped_column(Text)
    prerequisites: Mapped[list[dict]] = mapped_column(JSONB)
    evidence: Mapped[list[dict]] = mapped_column(JSONB)  # Passages that support "role".

    model: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
    reported_at: Mapped[datetime | None] = mapped_column(Timestamp)  # The user called it wrong.


class HiddenTerm(Base):
    """A term that the user does not want to see marked in a paper."""

    __tablename__ = "hidden_terms"
    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_id", "paper_id"],
            ["papers.owner_id", "papers.id"],
            name="fk_hidden_terms_paper",
            ondelete="CASCADE",
        ),
    )

    paper_id: Mapped[UUID] = mapped_column(primary_key=True)
    term_key: Mapped[str] = mapped_column(Text, primary_key=True)
    owner_id: Mapped[UUID]
