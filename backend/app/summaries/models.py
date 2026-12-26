"""Database table for AI summaries."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKeyConstraint, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base
from app.papers import models as papers_models  # noqa: F401  (this table refers to "papers")


class Summary(Base):
    """A saved part of a summary: some topics of the whole paper, or one section."""

    __tablename__ = "summaries"
    __table_args__ = (
        UniqueConstraint("owner_id", "paper_id", "part", name="uq_summaries_part"),
        ForeignKeyConstraint(
            ["owner_id", "paper_id"],
            ["papers.owner_id", "papers.id"],
            name="fk_summaries_paper",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID]
    paper_id: Mapped[UUID]
    part: Mapped[str] = mapped_column(Text)  # "problem", or "section-12" for the block 12.
    version: Mapped[int]  # Of the prompt.
    items: Mapped[list[dict]] = mapped_column(JSONB)  # Topic, text and sources.
    coverage: Mapped[int]  # How many percent of a section the model has read.
    model: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
