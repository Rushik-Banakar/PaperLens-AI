"""What the explanations API accepts and returns."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Depth = Literal["beginner", "intermediate", "advanced"]
Term = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=300, pattern=r"^[^\x00]*$"),
]


class ExplainRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paper_id: UUID
    term: Term  # A marked term, a prerequisite or selected words.
    position: Annotated[int, Field(ge=0, le=20_000)] | None = None  # The block it is in.
    depth: Depth


class HideTermRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    term: Term


class Prerequisite(BaseModel):
    term: str
    reason: str


class Evidence(BaseModel):
    position: int
    page: int
    section: str
    quote: str


class ExplanationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    term: str
    concept_key: str | None
    depth: Depth
    definition: str
    role: str
    example: str
    prerequisites: list[Prerequisite]
    evidence: list[Evidence]
    model: str
    created_at: datetime


class MarkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    term: str
    position: int
    start: int
    end: int


class StatusResponse(BaseModel):
    """What the user said about a concept. Empty while the learning memory is off."""

    key: str
    status: Literal["learning", "understood"]
    needs_review: bool


class ConceptsResponse(BaseModel):
    marks: list[MarkResponse]
    explanations: list[ExplanationResponse]
    statuses: list[StatusResponse]
