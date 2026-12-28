"""Marked terms in a paper, and AI explanations of them."""

from uuid import UUID

from fastapi import APIRouter, status

from app.api.dependencies import SignedInUser
from app.concepts import service
from app.concepts.schemas import (
    ConceptsResponse,
    ExplainRequest,
    ExplanationResponse,
    HideTermRequest,
    MarkResponse,
    StatusResponse,
)
from app.memory import service as memory

router = APIRouter(tags=["concepts"])


@router.get("/papers/{paper_id}/concepts")
def get_concepts(user: SignedInUser, paper_id: UUID) -> ConceptsResponse:
    marks, explanations = service.get_concepts(user.id, paper_id)
    return ConceptsResponse(
        marks=[MarkResponse.model_validate(m) for m in marks],
        explanations=[ExplanationResponse.model_validate(e) for e in explanations],
        statuses=[
            StatusResponse(key=row.key, status=row.status, needs_review=memory.needs_review(row))
            for row in memory.get_statuses(user.id)
        ],
    )


@router.post("/papers/{paper_id}/hidden-terms", status_code=status.HTTP_204_NO_CONTENT)
def hide_term(user: SignedInUser, paper_id: UUID, request: HideTermRequest) -> None:
    """Stop marking a term in this paper, for example because it is not a technical term."""
    service.hide_term(user.id, paper_id, request.term)


@router.post("/explanations")
def explain(user: SignedInUser, request: ExplainRequest) -> ExplanationResponse:
    """Returns the saved explanation, or asks the AI model for a new one."""
    return ExplanationResponse.model_validate(service.explain(user.id, request))


@router.post("/explanations/{explanation_id}/role")
def add_role(user: SignedInUser, explanation_id: UUID) -> ExplanationResponse:
    """Asks the AI model what the paper uses this term for."""
    return ExplanationResponse.model_validate(service.add_role(user.id, explanation_id))


@router.post("/explanations/{explanation_id}/report", status_code=status.HTTP_204_NO_CONTENT)
def report(user: SignedInUser, explanation_id: UUID) -> None:
    service.report(user.id, explanation_id)
