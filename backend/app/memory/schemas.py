"""What the learning memory API accepts and returns."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.accounts.schemas import NO_CONTROL_CHARACTERS

NoteText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=200, pattern=NO_CONTROL_CHARACTERS
    ),
]


class NoteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: NoteText


class NoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    text: str
    changed_at: datetime


class RememberedConcept(BaseModel):
    key: str
    name: str
    status: Literal["learning", "understood"]
    needs_review: bool
    changed_at: datetime


class MemoryResponse(BaseModel):
    notes: list[NoteResponse]
    concepts: list[RememberedConcept]  # What to look at again comes first.
