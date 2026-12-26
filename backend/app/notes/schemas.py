"""What the notes API accepts and returns."""

from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Kind = Literal["highlight", "bookmark", "note"]
# PostgreSQL text cannot hold a zero byte.
Body = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=20_000, pattern=r"^[^\x00]*$")
]
Position = Annotated[int, Field(ge=0, le=20_000)]
Offset = Annotated[int, Field(ge=0, le=50_000)]


class CreateNoteRequest(BaseModel):
    """A highlight needs a passage, a bookmark needs a position, a note needs text."""

    model_config = ConfigDict(extra="forbid")

    kind: Kind
    body: Body = ""
    paper_id: UUID | None = None
    position: Position | None = None
    start_offset: Offset | None = None
    end_offset: Offset | None = None

    @model_validator(mode="after")
    def check_place(self) -> Self:
        has_place = self.paper_id is not None and self.position is not None
        has_range = self.start_offset is not None and self.end_offset is not None
        no_range = self.start_offset is None and self.end_offset is None
        if self.kind == "highlight":
            valid = has_place and has_range and self.start_offset < self.end_offset
        elif self.kind == "bookmark":
            valid = has_place and no_range
        else:
            valid = self.position is None and no_range and self.body != ""
        if not valid:
            raise ValueError(f"This is not a complete {self.kind}")
        return self


class UpdateNoteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int
    body: Body


class NoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: Kind
    body: str
    paper_id: UUID | None  # Empty when the paper was deleted.
    paper_title: str
    section: str
    page: int | None
    position: int | None
    start_offset: int | None
    end_offset: int | None
    quote: str
    revision: int
    created_at: datetime
    updated_at: datetime


class NoteListResponse(BaseModel):
    items: list[NoteResponse]
    total: int
