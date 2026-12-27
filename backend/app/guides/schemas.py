"""What the Research-to-Code API accepts and returns. The contents are also saved like this."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.search.context import Place

StepKey = Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,80}$")]
StepTitle = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80, pattern=r"\w")
]


class WriteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    replace: bool = Field(False, description="Write it again, even if it is already saved")


class GuideRequest(WriteRequest):
    step: StepKey


class StepRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: StepTitle


class Statement(BaseModel):
    text: str
    places: list[Place]


# --- The roadmap


class Step(BaseModel):
    key: str
    title: str
    text: str
    places: list[Place]
    is_own: bool = False  # Added by the user, so it has no text.


class Roadmap(BaseModel):
    steps: list[Step]  # In the order to build them.


# --- The guide to one step


class Symbol(BaseModel):
    name: str
    size: int
    meaning: str
    place: Place | None  # Empty if the value is only an example.


class Shape(BaseModel):
    name: str
    shape: str  # "(B, h, L, d_k)"
    example: str  # "(2, 8, 10, 64)", or empty if we could not calculate it.
    role: str


class CodeSource(Place):
    """The passage behind a mark like [C2] in the code."""

    number: int
    quote: str


class CodeMistake(BaseModel):
    line: int
    text: str


class RelatedEquation(Place):
    number: str


class RelatedFigure(Place):
    label: str


class Guide(BaseModel):
    overview: Statement
    steps: list[Statement]
    pseudocode: list[str]
    symbols: list[Symbol]
    shapes: list[Shape]
    concepts: list[str]
    code: str
    sources: list[CodeSource]
    assumptions: list[str]
    mistakes: list[CodeMistake]  # What our check still found after the last try.
    corrections: int  # How many times the AI had to correct its code.
    equations: list[RelatedEquation]
    figures: list[RelatedFigure]


# --- Checking your work


class Experiment(BaseModel):
    title: str
    task: str
    dataset: str
    metric: str
    paper_result: Statement | None
    expectation: str  # The AI's own guess, never a result.


class Validation(BaseModel):
    experiments: list[Experiment]
    missing: list[str]  # Details that the AI did not find in the paper.
    hardware: Statement | None  # What the authors used.
    small_version: str


# --- The official code


class Repository(BaseModel):
    name: str  # "google-research/bert"
    url: str
    is_official: bool  # The authors call it their own code.
    found_in: Literal["paper", "arxiv"]
    quote: str
    place: Place | None
    # "missing": GitHub does not know it. "unchecked": GitHub did not answer.
    state: Literal["found", "missing", "unchecked"]
    description: str = ""
    stars: int | None = None
    license: str = ""
    is_archived: bool = False


class Repositories(BaseModel):
    items: list[Repository]


# --- Responses


class Part(BaseModel):
    model: str | None
    created_at: datetime
    is_outdated: bool


class RoadmapPart(Part):
    content: Roadmap


class ValidationPart(Part):
    content: Validation


class RepositoriesPart(Part):
    content: Repositories


class GuidePart(Part):
    step: str
    content: Guide


class CodeResponse(BaseModel):
    title: str
    arxiv_id: str | None
    roadmap: RoadmapPart | None
    guides: list[GuidePart]
    validation: ValidationPart | None
    repositories: RepositoriesPart | None
