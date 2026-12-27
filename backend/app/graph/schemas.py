"""What the concept graph API accepts and returns."""

from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.graph.building import Kind, Origin, Status

Key = Annotated[str, StringConstraints(min_length=1, max_length=300, pattern=r"^[^\x00]*$")]


class StatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: Key
    status: Status


class LinksRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paper_id: UUID


class NamedConcept(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    name: str
    status: Status
    needs_review: bool


class ShownConcept(NamedConcept):
    subject: str
    is_in_papers: bool


class ShownEdge(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    first: str
    then: str
    kind: Kind
    origin: Origin


class GraphPaper(BaseModel):
    paper_id: UUID
    title: str
    can_link: bool  # The AI has not looked for connections in it yet.


class GraphResponse(BaseModel):
    concepts: list[ShownConcept]
    edges: list[ShownEdge]
    total: int  # How many concepts match. Only the most important ones are shown.
    papers: list[GraphPaper]
    subjects: list[str]
    names: list[NamedConcept]  # All concepts, for the search box.


class ProofResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    text: str
    paper_id: UUID | None
    title: str
    section: str
    page: int
    position: int


class Connection(BaseModel):
    concept: NamedConcept
    origin: Origin
    proofs: list[ProofResponse]


class MentionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    paper_id: UUID
    title: str
    count: int
    section: str
    page: int
    position: int


class StepResponse(BaseModel):
    concept: NamedConcept
    reason: str | None  # The name of the concept that needs this one.
    is_certain: bool


class PathResponse(BaseModel):
    steps: list[StepResponse]
    skipped: list[str]
    loops: list[tuple[str, str]]


class ConceptResponse(NamedConcept):
    subject: str
    meaning: str
    is_meaning_by_ai: bool
    needs: list[Connection]
    leads_to: list[Connection]
    related: list[Connection]
    papers: list[MentionResponse]
    path: PathResponse


class LinksResponse(BaseModel):
    found: int
