"""Database tables for what the AI wrote about figures and tables."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKeyConstraint, Index, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base
from app.papers import models as papers_models  # noqa: F401  (these tables refer to "papers")


class FigureAnalysis(Base):
    """The explanation of one figure or table."""

    __tablename__ = "figure_analyses"
    __table_args__ = (
        UniqueConstraint("owner_id", "paper_id", "position", name="uq_figure_analyses"),
        ForeignKeyConstraint(
            ["owner_id", "paper_id"],
            ["papers.owner_id", "papers.id"],
            name="fk_figure_analyses_paper",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID]
    paper_id: Mapped[UUID]
    position: Mapped[int]  # The block of the figure.
    version: Mapped[int]  # Of the prompt.
    content: Mapped[dict] = mapped_column(JSONB)  # "Analysis" in schemas.py.
    model: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FigureQuestion(Base):
    """A question about one figure or table, with its answer."""

    __tablename__ = "figure_questions"
    __table_args__ = (
        Index("ix_figure_questions_figure", "owner_id", "paper_id", "position", "created_at"),
        ForeignKeyConstraint(
            ["owner_id", "paper_id"],
            ["papers.owner_id", "papers.id"],
            name="fk_figure_questions_paper",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID]
    paper_id: Mapped[UUID]
    position: Mapped[int]
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[dict] = mapped_column(JSONB)  # "FigureAnswer" in schemas.py.
    model: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
