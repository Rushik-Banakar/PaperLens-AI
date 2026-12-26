"""Database table that counts AI calls."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.accounts.models import User
from app.infrastructure.database import Base


class AiCall(Base):
    """One request to an AI provider. Never contains the question or the answer."""

    __tablename__ = "ai_calls"
    __table_args__ = (Index("ix_ai_calls_recent", "owner_id", text("created_at DESC")),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey(User.id, ondelete="CASCADE"))
    task: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(Text)
    outcome: Mapped[str] = mapped_column(Text)  # "ok", or what went wrong.
    prompt_tokens: Mapped[int] = mapped_column(server_default="0")
    answer_tokens: Mapped[int] = mapped_column(server_default="0")
    milliseconds: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
