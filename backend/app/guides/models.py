"""Database table for Research-to-Code."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKeyConstraint, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base
from app.papers import models as papers_models  # noqa: F401  (this table refers to "papers")


class CodePart(Base):
    """One saved part: the roadmap of a paper, or the guide to one step of it."""

    __tablename__ = "code_parts"
    __table_args__ = (
        UniqueConstraint("owner_id", "paper_id", "part", name="uq_code_parts_part"),
        ForeignKeyConstraint(
            ["owner_id", "paper_id"],
            ["papers.owner_id", "papers.id"],
            name="fk_code_parts_paper",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID]
    paper_id: Mapped[UUID]
    # "roadmap", "repositories", "validation", or "guide:" and the key of a step.
    part: Mapped[str] = mapped_column(Text)
    version: Mapped[int]  # Of the prompts.
    content: Mapped[dict] = mapped_column(JSONB)  # See schemas.py.
    model: Mapped[str | None] = mapped_column(Text)  # Empty if no AI was needed.
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
