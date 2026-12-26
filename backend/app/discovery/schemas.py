"""What the discovery API accepts and returns."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.discovery.papers import FoundPaper
from app.discovery.service import MAX_PAGE
from app.discovery.sources import Domain

Year = Annotated[int, Field(ge=1900, le=2100)]


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    domain: Domain = "all"
    source: Literal["arxiv", "openalex"] | None = None  # None means both.
    year_from: Year | None = None
    year_to: Year | None = None
    only_open: bool = False
    page: Annotated[int, Field(ge=1, le=MAX_PAGE)] = 1


class ArxivCopyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    first_author: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ]


class ArxivCopyResponse(BaseModel):
    arxiv_id: str | None


class FoundPaperResponse(BaseModel):
    title: str
    authors: list[str]
    author_count: int
    year: int | None
    venue: str
    abstract: str
    reason: str  # A sentence from the abstract that fits the search.
    sources: list[Literal["arxiv", "openalex"]]
    arxiv_id: str | None
    openalex_id: str | None
    citations: int | None
    is_open: bool
    link: str
    paper_id: UUID | None  # The user's own copy.

    @classmethod
    def from_paper(
        cls, paper: FoundPaper, paper_id: UUID | None, reason: str = ""
    ) -> "FoundPaperResponse":
        return cls(
            title=paper.title,
            authors=list(paper.authors[:6]),
            author_count=len(paper.authors),
            year=paper.year,
            venue=paper.venue,
            abstract=paper.abstract,
            reason=reason,
            sources=list(paper.sources),
            arxiv_id=paper.arxiv_id,
            openalex_id=paper.openalex_id,
            citations=paper.citations,
            is_open=paper.is_open,
            link=paper.link,
            paper_id=paper_id,
        )


class SearchResponse(BaseModel):
    papers: list[FoundPaperResponse]
    problems: list[str]
    has_more: bool


class RelatedResponse(BaseModel):
    title: str
    foundations: list[FoundPaperResponse]
    references: list[FoundPaperResponse]
    cited_by: list[FoundPaperResponse]
    similar: list[FoundPaperResponse]
    reference_count: int
    problems: list[str]
