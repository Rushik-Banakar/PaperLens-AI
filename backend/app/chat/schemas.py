"""What the chat API accepts and returns."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Mode = Literal["paper", "sources"]
Status = Literal["writing", "complete", "not_found", "stopped", "failed"]


def _text(max_length: int):
    return StringConstraints(
        strip_whitespace=True, min_length=1, max_length=max_length, pattern=r"^[^\x00]*$"
    )


class SelectedPassage(BaseModel):
    """Words that the user selected in one block of the paper."""

    model_config = ConfigDict(extra="forbid")

    position: Annotated[int, Field(ge=0, le=20_000)]
    quote: Annotated[str, _text(1500)]


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID  # Of the new turn. Send the last one again to get a new answer.
    conversation_id: UUID | None = None  # Empty starts a new conversation.
    question: Annotated[str, _text(1000)]
    passage: SelectedPassage | None = None
    mode: Mode = "paper"


class Source(BaseModel):
    """Where a statement comes from. "number" is the 1 in the mark [C1]."""

    number: int
    kind: Literal["paper", "library", "arxiv"]
    title: str  # Of the paper it comes from.
    paper_id: UUID | None  # Empty for arXiv.
    arxiv_id: str | None
    section: str
    page: int | None
    position: int | None
    quote: str


class TurnResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    question: str
    passage: SelectedPassage | None
    mode: Mode
    status: Status
    answer: str
    sources: list[Source]
    follow_ups: list[str]
    problem: str | None
    model: str | None


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    updated_at: datetime


class ConversationListResponse(BaseModel):
    items: list[ConversationResponse]


class ConversationDetails(ConversationResponse):
    turns: list[TurnResponse]
