"""Compare 2 to 5 papers, and ask questions across them."""

from uuid import UUID

from fastapi import APIRouter

from app.api.dependencies import SignedInUser
from app.comparisons import service
from app.comparisons.models import ComparisonQuestion
from app.comparisons.schemas import (
    Analysis,
    AnalysisResponse,
    ComparedPaper,
    CompareRequest,
    ComparisonAnswer,
    ComparisonList,
    ComparisonResponse,
    ListedComparison,
    ListedPaper,
    QuestionRequest,
    QuestionResponse,
    WriteRequest,
)

router = APIRouter(prefix="/comparisons", tags=["comparisons"])


@router.get("")
def list_comparisons(user: SignedInUser) -> ComparisonList:
    return ComparisonList(
        items=[
            ListedComparison(
                id=comparison.id,
                created_at=comparison.created_at,
                is_written=comparison.content is not None,
                papers=[
                    ListedPaper(title=paper.title, is_deleted=paper.paper_id is None)
                    for paper in papers
                ],
            )
            for comparison, papers in service.list_all(user.id)
        ]
    )


@router.post("")
def compare(user: SignedInUser, request: CompareRequest) -> ComparisonResponse:
    """Starts a comparison, or opens the saved one with the same papers. Never asks the AI."""
    return _to_response(service.create(user.id, request.paper_ids))


@router.get("/{comparison_id}")
def get_comparison(user: SignedInUser, comparison_id: UUID) -> ComparisonResponse:
    return _to_response(service.get(user.id, comparison_id))


@router.delete("/{comparison_id}", status_code=204)
def delete_comparison(user: SignedInUser, comparison_id: UUID) -> None:
    service.remove(user.id, comparison_id)


@router.post("/{comparison_id}/analysis")
def write_analysis(
    user: SignedInUser, comparison_id: UUID, request: WriteRequest
) -> ComparisonResponse:
    """Returns the saved comparison, or asks the AI model to write it."""
    return _to_response(service.write(user.id, comparison_id, request.replace))


@router.post("/{comparison_id}/questions")
def ask(user: SignedInUser, comparison_id: UUID, request: QuestionRequest) -> QuestionResponse:
    return _to_question(service.ask(user.id, comparison_id, request.question))


def _to_response(report: service.Report) -> ComparisonResponse:
    comparison = report.comparison
    analysis = None
    if comparison.content is not None:
        analysis = AnalysisResponse(
            content=Analysis.model_validate(comparison.content),
            model=comparison.model,
            written_at=comparison.written_at,
            is_outdated=report.is_outdated,
        )
    return ComparisonResponse(
        id=comparison.id,
        created_at=comparison.created_at,
        papers=[_to_paper(member) for member in report.members],
        analysis=analysis,
        questions=[_to_question(question) for question in report.questions],
    )


def _to_paper(member: service.Member) -> ComparedPaper:
    paper = member.paper
    return ComparedPaper(
        number=member.number,
        paper_id=paper and paper.id,
        title=member.title,
        name=member.name,
        authors=paper.authors if paper else [],
        arxiv_id=paper and paper.arxiv_id,
        published=service.published(paper.arxiv_id) if paper else None,
        items=list(member.items.values()),
        missing_parts=member.missing_parts,
    )


def _to_question(row: ComparisonQuestion) -> QuestionResponse:
    return QuestionResponse(
        id=row.id,
        question=row.question,
        answer=ComparisonAnswer.model_validate(row.answer),
        model=row.model,
        created_at=row.created_at,
    )
