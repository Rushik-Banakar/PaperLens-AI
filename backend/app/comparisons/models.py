"""Database tables for comparisons of several papers."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.accounts.models import User
from app.infrastructure.database import Base
from app.papers import models as papers_models  # noqa: F401  (these tables refer to "papers")

Timestamp = DateTime(timezone=True)


class Comparison(Base):
    """A saved report. Its papers never change: other papers make a new comparison."""

    __tablename__ = "comparisons"
    __table_args__ = (
        UniqueConstraint("owner_id", "id", name="uq_comparisons_owner_id"),
        Index("ix_comparisons_newest", "owner_id", text("created_at DESC")),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey(User.id, ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())

    # Empty until the AI has compared the papers.
    content: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))  # "Analysis".
    model: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int | None]  # Of the prompt.
    written_at: Mapped[datetime | None] = mapped_column(Timestamp)


class ComparisonPaper(Base):
    __tablename__ = "comparison_papers"
    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_id", "comparison_id"],
            ["comparisons.owner_id", "comparisons.id"],
            name="fk_comparison_papers_comparison",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["owner_id", "paper_id"],
            ["papers.owner_id", "papers.id"],
            name="fk_comparison_papers_paper",
            ondelete="SET NULL (paper_id)",
        ),
        Index("ix_comparison_papers_paper", "owner_id", "paper_id"),
    )

    comparison_id: Mapped[UUID] = mapped_column(primary_key=True)
    number: Mapped[int] = mapped_column(primary_key=True)  # 1 is the first column.
    owner_id: Mapped[UUID]
    paper_id: Mapped[UUID | None]  # Empty after the paper was deleted.
    title: Mapped[str] = mapped_column(Text)


class ComparisonQuestion(Base):
    """A question across the papers of a comparison, with its answer."""

    __tablename__ = "comparison_questions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_id", "comparison_id"],
            ["comparisons.owner_id", "comparisons.id"],
            name="fk_comparison_questions_comparison",
            ondelete="CASCADE",
        ),
        Index("ix_comparison_questions", "owner_id", "comparison_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID]
    comparison_id: Mapped[UUID]
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[dict] = mapped_column(JSONB)  # "ComparisonAnswer" in schemas.py.
    model: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
