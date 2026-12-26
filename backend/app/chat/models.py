"""Database tables for conversations about a paper."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base
from app.papers import models as papers_models  # noqa: F401  (these tables refer to "papers")

Timestamp = DateTime(timezone=True)


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (
        UniqueConstraint("owner_id", "id", name="uq_conversations_owner_id"),
        ForeignKeyConstraint(
            ["owner_id", "paper_id"],
            ["papers.owner_id", "papers.id"],
            name="fk_conversations_paper",
            ondelete="CASCADE",
        ),
        Index("ix_conversations_paper", "owner_id", "paper_id", text("updated_at DESC")),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID]
    paper_id: Mapped[UUID]
    title: Mapped[str] = mapped_column(Text)  # The first question.
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())


class Turn(Base):
    """One question and its answer."""

    __tablename__ = "turns"
    __table_args__ = (
        UniqueConstraint("conversation_id", "number", name="uq_turns_number"),
        CheckConstraint("mode IN ('paper', 'sources')", name="ck_turns_mode"),
        CheckConstraint(
            "status IN ('writing', 'complete', 'not_found', 'stopped', 'failed')",
            name="ck_turns_status",
        ),
        ForeignKeyConstraint(
            ["owner_id", "conversation_id"],
            ["conversations.owner_id", "conversations.id"],
            name="fk_turns_conversation",
            ondelete="CASCADE",
        ),
    )

    # Chosen by the browser. So a repeated request never adds the same question twice.
    id: Mapped[UUID] = mapped_column(primary_key=True)
    owner_id: Mapped[UUID]
    conversation_id: Mapped[UUID]
    number: Mapped[int]
    question: Mapped[str] = mapped_column(Text)
    passage: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))  # Selected text.
    mode: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text, server_default="")  # With marks like [C1].
    sources: Mapped[list[dict]] = mapped_column(JSONB, server_default="[]")
    follow_ups: Mapped[list[str]] = mapped_column(JSONB, server_default="[]")
    problem: Mapped[str | None] = mapped_column(Text)  # A sentence for the user.
    model: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
