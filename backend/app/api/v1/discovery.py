"""Find new papers. Adding one to the library is POST /papers/import."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.api.dependencies import SignedInUser
from app.core.errors import AppError
from app.discovery import service
from app.discovery.papers import FoundPaper
from app.discovery.schemas import (
    ArxivCopyRequest,
    ArxivCopyResponse,
    FoundPaperResponse,
    RelatedResponse,
    SearchRequest,
    SearchResponse,
)
from app.papers.arxiv import PAPER_ID

router = APIRouter(prefix="/discovery", tags=["discovery"])


# POST, because web addresses end up in log files and a search is private.
@router.post("/search")
def search(user: SignedInUser, request: SearchRequest) -> SearchResponse:
    if request.year_from and request.year_to and request.year_from > request.year_to:
        raise AppError(422, "WRONG_YEARS", "The first year must be before the last year.")
    result = service.search(**request.model_dump())
    copies = service.find_in_library(user.id, result.papers)
    return SearchResponse(
        papers=[
            FoundPaperResponse.from_paper(
                paper, copy, service.find_reason(request.question, paper.abstract)
            )
            for paper, copy in zip(result.papers, copies, strict=True)
        ],
        problems=result.problems,
        has_more=result.has_more,
    )


@router.post("/arxiv-copy")
def find_arxiv_copy(user: SignedInUser, request: ArxivCopyRequest) -> ArxivCopyResponse:
    """Is a paper from OpenAlex also on arXiv, so that it can be added to the library?"""
    return ArxivCopyResponse(arxiv_id=service.find_arxiv_id(request.title, request.first_author))


@router.get("/related")
def find_related(
    user: SignedInUser,
    paper_id: UUID | None = None,
    openalex_id: Annotated[str | None, Query(pattern=r"^W\d{1,12}$")] = None,
    arxiv_id: Annotated[str | None, Query(pattern=f"^{PAPER_ID}$")] = None,
) -> RelatedResponse:
    """Papers around one from the library, or around a search result."""
    if [paper_id, openalex_id, arxiv_id].count(None) != 2:
        raise AppError(422, "ONE_PAPER", "Choose one paper.")
    found = service.find_related(user.id, paper_id, openalex_id, arxiv_id)

    def convert(papers: list[FoundPaper]) -> list[FoundPaperResponse]:
        copies = service.find_in_library(user.id, papers)
        pairs = zip(papers, copies, strict=True)
        return [FoundPaperResponse.from_paper(paper, copy) for paper, copy in pairs]

    return RelatedResponse(
        title=found.title,
        foundations=convert(found.foundations),
        references=convert(found.references),
        cited_by=convert(found.cited_by),
        similar=convert(found.similar),
        reference_count=found.reference_count,
        problems=found.problems,
    )
