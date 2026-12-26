"""What the figures API accepts and returns. Analyses and answers are also saved in this form."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.search.context import Place

FigureKind = Literal["diagram", "chart", "table", "image"]


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    replace: bool = False  # Write it again.


class QuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]


class Part(BaseModel):
    """A component of a diagram, an axis or line of a chart, or a column of a table."""

    name: str
    role: str
    place: Place | None  # Where the paper explains it.


class Finding(BaseModel):
    text: str
    # Are all its numbers also in the text of the paper? Empty if it has no numbers.
    is_confirmed: bool | None


class Analysis(BaseModel):
    kind: FigureKind
    # False if the model only had the caption and the text of the paper.
    from_picture: bool
    overview: str
    purpose: str
    how_to_read: str
    unreadable: str
    parts: list[Part]
    findings: list[Finding]
    concepts: list[str]


class FigureAnswer(BaseModel):
    text: str
    from_picture: bool
    is_confirmed: bool | None  # Like in a finding.
    places: list[Place]


class FigureSummary(BaseModel):
    position: int
    kind: Literal["figure", "table"]
    label: str
    part: int
    caption: str
    section: str
    page: int
    text: str  # Only for tables.
    picture: dict[str, int] | None  # Width and height.


class FiguresResponse(BaseModel):
    title: str
    arxiv_id: str | None
    figures: list[FigureSummary]


class Mention(Place):
    text: str


class EquationLink(Place):
    number: str


class AnalysisResponse(BaseModel):
    content: Analysis
    equations: list[EquationLink]
    model: str
    created_at: datetime
    is_outdated: bool


class QuestionResponse(BaseModel):
    id: UUID
    question: str
    answer: FigureAnswer
    model: str
    created_at: datetime


class FigureResponse(BaseModel):
    mentions: list[Mention]
    analysis: AnalysisResponse | None
    questions: list[QuestionResponse]
