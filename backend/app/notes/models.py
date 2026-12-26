"""Database table for notes, highlights and bookmarks."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.accounts.models import User
from app.infrastructure.database import Base
from app.papers import models as papers_models  # noqa: F401  (this table refers to "papers")

Timestamp = DateTime(timezone=True)


class Note(Base):
    """Something the user saved: a highlighted passage, a bookmarked place or a free note.

    "body" is the user's own text. It can be empty for highlights and bookmarks.
    The place is a block's position. Offsets count Unicode characters, like Python does.
    """

    __tablename__ = "notes"
    __table_args__ = (
        CheckConstraint("kind IN ('highlight', 'bookmark', 'note')", name="ck_notes_kind"),
        CheckConstraint(
            "CASE kind WHEN 'highlight' THEN position IS NOT NULL"
            " AND start_offset IS NOT NULL AND end_offset > start_offset"
            " WHEN 'bookmark' THEN position IS NOT NULL ELSE position IS NULL END",
            name="ck_notes_place",
        ),
        ForeignKeyConstraint(
            ["owner_id", "paper_id"],
            ["papers.owner_id", "papers.id"],
            name="fk_notes_paper",
            ondelete="SET NULL (paper_id)",
        ),
        Index("ix_notes_newest", "owner_id", text("updated_at DESC")),
        Index("ix_notes_paper", "owner_id", "paper_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey(User.id, ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text, server_default="")

    # Copied from the paper, so the note still makes sense after the paper is deleted.
    paper_id: Mapped[UUID | None]
    paper_title: Mapped[str] = mapped_column(Text, server_default="")
    section: Mapped[str] = mapped_column(Text, server_default="")
    page: Mapped[int | None]
    position: Mapped[int | None]
    start_offset: Mapped[int | None]
    end_offset: Mapped[int | None]
    quote: Mapped[str] = mapped_column(Text, server_default="")

    revision: Mapped[int] = mapped_column(server_default="1")
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
