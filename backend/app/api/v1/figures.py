"""Explanations of the figures and tables in a paper, and questions about them."""

from uuid import UUID

from fastapi import APIRouter

from app.api.dependencies import SignedInUser
from app.concepts.passages import Passage
from app.figures import prompt, service
from app.figures.finder import Equation
from app.figures.models import FigureAnalysis, FigureQuestion
from app.figures.schemas import (
    Analysis,
    AnalysisResponse,
    AnalyzeRequest,
    EquationLink,
    FigureAnswer,
    FigureResponse,
    FiguresResponse,
    FigureSummary,
    Mention,
    QuestionRequest,
    QuestionResponse,
)

router = APIRouter(prefix="/papers/{paper_id}/figures", tags=["figures"])


@router.get("")
def list_figures(user: SignedInUser, paper_id: UUID) -> FiguresResponse:
    paper, figures = service.list_figures(user.id, paper_id)
    return FiguresResponse(
        title=paper.title,
        arxiv_id=paper.arxiv_id,
        figures=[
            FigureSummary(
                position=figure.block.position,
                kind=figure.block.kind,
                label=figure.label,
                part=figure.part,
                caption=figure.caption,
                section=figure.section,
                page=figure.block.page,
                text=figure.block.text if figure.block.kind == "table" else "",
                picture=size,
            )
            for figure, size in figures
        ],
    )


@router.get("/{position}")
def get_figure(user: SignedInUser, paper_id: UUID, position: int) -> FigureResponse:
    """What the paper says about it, and what the AI has already written. Never asks the AI."""
    details = service.get_details(user.id, paper_id, position)
    return FigureResponse(
        mentions=[_to_mention(passage) for passage in details.mentions],
        analysis=details.analysis and _to_analysis(details.analysis, details.equations),
        questions=[_to_question(question) for question in details.questions],
    )


@router.post("/{position}")
def analyze(
    user: SignedInUser, paper_id: UUID, position: int, request: AnalyzeRequest
) -> AnalysisResponse:
    """Returns the saved explanation, or asks the AI model to write it."""
    return _to_analysis(*service.analyze(user.id, paper_id, position, request.replace))


@router.post("/{position}/questions")
def ask(
    user: SignedInUser, paper_id: UUID, position: int, request: QuestionRequest
) -> QuestionResponse:
    return _to_question(service.ask(user.id, paper_id, position, request.question))


def _to_mention(passage: Passage) -> Mention:
    return Mention(
        section=passage.section, page=passage.page, position=passage.position, text=passage.text
    )


def _to_analysis(analysis: FigureAnalysis, equations: list[Equation]) -> AnalysisResponse:
    return AnalysisResponse(
        content=Analysis.model_validate(analysis.content),
        equations=[EquationLink(**vars(equation)) for equation in equations],
        model=analysis.model,
        created_at=analysis.created_at,
        is_outdated=analysis.version != prompt.VERSION,
    )


def _to_question(row: FigureQuestion) -> QuestionResponse:
    return QuestionResponse(
        id=row.id,
        question=row.question,
        answer=FigureAnswer.model_validate(row.answer),
        model=row.model,
        created_at=row.created_at,
    )
