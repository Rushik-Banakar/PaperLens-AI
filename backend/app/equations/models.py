"""Database table for what the AI wrote about equations."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base
from app.papers import models as papers_models  # noqa: F401  (this table refers to "papers")


class EquationPart(Base):
    """An explanation, a derivation or an example of one equation."""

    __tablename__ = "equation_parts"
    __table_args__ = (
        UniqueConstraint("owner_id", "paper_id", "position", "part", name="uq_equation_parts"),
        CheckConstraint(
            "part IN ('explanation', 'derivation', 'example')", name="ck_equation_parts_part"
        ),
        ForeignKeyConstraint(
            ["owner_id", "paper_id"],
            ["papers.owner_id", "papers.id"],
            name="fk_equation_parts_paper",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID]
    paper_id: Mapped[UUID]
    position: Mapped[int]  # The block of the equation.
    part: Mapped[str] = mapped_column(Text)
    version: Mapped[int]  # Of the prompt.
    content: Mapped[dict] = mapped_column(JSONB)  # See schemas.py for each part.
    model: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
