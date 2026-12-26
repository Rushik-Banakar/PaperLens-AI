"""What the comparison API accepts and returns, and what we save of an AI answer.

A paper is named by its number in the comparison, starting with 1. So the saved texts still
make sense after a paper was deleted.
"""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.search.context import Place
from app.summaries.schemas import SummaryItem


class CompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paper_ids: Annotated[list[UUID], Field(min_length=2, max_length=5)]

    @field_validator("paper_ids")
    @classmethod
    def check_different(cls, ids: list[UUID]) -> list[UUID]:
        if len(set(ids)) < len(ids):
            raise ValueError("Choose each paper only once")
        return ids


class WriteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    replace: bool = Field(False, description="Write it again, even if it is already saved")


class QuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=1000)
    ]


class PaperPlace(Place):
    paper: int


class Point(BaseModel):
    """A statement about two or more of the papers."""

    title: str
    text: str
    places: list[PaperPlace]


class Result(BaseModel):
    paper: int
    value: str


class Benchmark(BaseModel):
    """Results on one dataset with one metric. With one paper, there is nothing to compare."""

    dataset: str
    metric: str
    results: list[Result]


class Analysis(BaseModel):
    similarities: list[Point]
    differences: list[Point]
    conflicts: list[Point]
    benchmarks: list[Benchmark]
    conclusion: Point | None


class AnalysisResponse(BaseModel):
    content: Analysis
    model: str
    written_at: datetime
    is_outdated: bool  # Our prompt or a summary has changed since then.


class ComparedPaper(BaseModel):
    number: int
    paper_id: UUID | None  # Empty after the paper was deleted.
    title: str
    name: str  # Short, for texts and narrow columns.
    authors: list[str]
    arxiv_id: str | None
    published: str | None  # "2017-06", only known for papers from arXiv.
    items: list[SummaryItem]
    missing_parts: list[str]  # Parts of the summary that must be written first.


class AnswerSource(PaperPlace):
    number: int  # The 1 in the mark "[C1]".
    quote: str


class ComparisonAnswer(BaseModel):
    text: str
    was_found: bool
    sources: list[AnswerSource]
    not_cited: list[int]  # Papers that the answer names no passage of.


class QuestionResponse(BaseModel):
    id: UUID
    question: str
    answer: ComparisonAnswer
    model: str
    created_at: datetime


class ComparisonResponse(BaseModel):
    id: UUID
    created_at: datetime
    papers: list[ComparedPaper]
    analysis: AnalysisResponse | None
    questions: list[QuestionResponse]


class ListedPaper(BaseModel):
    title: str
    is_deleted: bool


class ListedComparison(BaseModel):
    id: UUID
    created_at: datetime
    is_written: bool
    papers: list[ListedPaper]


class ComparisonList(BaseModel):
    items: list[ListedComparison]
