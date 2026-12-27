"""Database tables for what PaperLens remembers about a user.

Both belong to the user and not to a paper, so they stay when a paper is deleted.
"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.accounts.models import User
from app.infrastructure.database import Base

Timestamp = DateTime(timezone=True)


class ConceptStatus(Base):
    """How well the user knows a concept. Only the user's own choice changes it."""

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


class MemoryNote(Base):
    """A sentence the user wrote about themself, like "Use PyTorch examples"."""

    __tablename__ = "memory_notes"
    __table_args__ = (Index("ix_memory_notes_owner", "owner_id"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey(User.id, ondelete="CASCADE"))
    text: Mapped[str] = mapped_column(Text)
    changed_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
