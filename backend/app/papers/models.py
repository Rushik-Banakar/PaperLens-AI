"""Database tables for papers."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    LargeBinary,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.accounts.models import User
from app.infrastructure.database import Base

Timestamp = DateTime(timezone=True)
NO_PAGE = 0  # The page of every block that comes from a web page, see web_import.py.


class Paper(Base):
    """One paper. The row also tracks its processing, so there is no separate queue."""

    __tablename__ = "papers"
    __table_args__ = (
        UniqueConstraint("owner_id", "id", name="uq_papers_owner_id"),
        UniqueConstraint("owner_id", "content_hash", name="uq_papers_content"),
        CheckConstraint(
            "status IN ('queued', 'processing', 'ready', 'partial', 'failed', 'canceled')",
            name="ck_papers_status",
        ),
        CheckConstraint("stage IN ('checking', 'reading', 'saving')", name="ck_papers_stage"),
        Index("ix_papers_library", "owner_id", text("created_at DESC")),
        Index(
            "ix_papers_waiting",
            "created_at",
            postgresql_where=text("status IN ('queued', 'processing')"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey(User.id, ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(Text)
    authors: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    file_name: Mapped[str] = mapped_column(Text)
    arxiv_id: Mapped[str | None] = mapped_column(Text)
    content_hash: Mapped[bytes] = mapped_column(LargeBinary)
    byte_count: Mapped[int]
    page_count: Mapped[int | None]  # Empty before the check, and for a web page.
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())

    status: Mapped[str] = mapped_column(Text, server_default="queued")
    stage: Mapped[str | None] = mapped_column(Text)
    problem: Mapped[str | None] = mapped_column(Text)  # A code from problems.py.
    attempts: Mapped[int] = mapped_column(server_default="0")
    # Goes up each time a worker takes the paper. An old worker can then no longer save.
    claim: Mapped[int] = mapped_column(server_default="0")
    claimed_until: Mapped[datetime | None] = mapped_column(Timestamp)
    # Which version of the search index this paper has. Empty: not searchable yet.
    indexed_version: Mapped[int | None]
    index_attempts: Mapped[int] = mapped_column(server_default="0")

    last_read_at: Mapped[datetime | None] = mapped_column(Timestamp)
    read_position: Mapped[int] = mapped_column(server_default="0")  # A block.
    read_percent: Mapped[int] = mapped_column(server_default="0")


class PaperFile(Base):
    __tablename__ = "paper_files"
    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_id", "paper_id"],
            ["papers.owner_id", "papers.id"],
            name="fk_paper_files_paper",
            ondelete="CASCADE",
        ),
    )

    paper_id: Mapped[UUID] = mapped_column(primary_key=True)
    owner_id: Mapped[UUID]
    content: Mapped[bytes] = mapped_column(LargeBinary)


class Block(Base):
    """One piece of the article, such as a heading, a paragraph or a table."""

    __tablename__ = "blocks"
    __table_args__ = (
        UniqueConstraint("owner_id", "id", name="uq_blocks_owner_id"),
        UniqueConstraint("paper_id", "position", name="uq_blocks_position"),
        CheckConstraint(
            "kind IN ('title', 'heading', 'paragraph', 'list_item', 'equation', 'table', "
            "'figure', 'code', 'footnote')",
            name="ck_blocks_kind",
        ),
        ForeignKeyConstraint(
            ["owner_id", "paper_id"],
            ["papers.owner_id", "papers.id"],
            name="fk_blocks_paper",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID]
    paper_id: Mapped[UUID]
    position: Mapped[int]
    kind: Mapped[str] = mapped_column(Text)
    level: Mapped[int | None]  # Only for headings: 1 is a main section.
    text: Mapped[str] = mapped_column(Text)
    caption: Mapped[str] = mapped_column(Text, server_default="")
    page: Mapped[int]


class BlockPicture(Base):
    """How a figure, table or equation looks in the PDF."""

    __tablename__ = "block_pictures"
    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_id", "block_id"],
            ["blocks.owner_id", "blocks.id"],
            name="fk_block_pictures_block",
            ondelete="CASCADE",
        ),
    )

    block_id: Mapped[UUID] = mapped_column(primary_key=True)
    owner_id: Mapped[UUID]
    png: Mapped[bytes] = mapped_column(LargeBinary)
    width: Mapped[int]
    height: Mapped[int]
