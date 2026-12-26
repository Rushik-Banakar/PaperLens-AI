"""AI summaries of a paper and of its sections."""

from uuid import UUID

from fastapi import APIRouter

from app.api.dependencies import SignedInUser
from app.summaries import prompt, service
from app.summaries.models import Summary
from app.summaries.schemas import (
    SectionResponse,
    SummarizeRequest,
    SummaryPart,
    SummaryResponse,
)

router = APIRouter(tags=["summaries"])


@router.get("/papers/{paper_id}/summary")
def get_summary(user: SignedInUser, paper_id: UUID) -> SummaryResponse:
    """The parts that were already written, and the sections that can be summarized."""
    summaries, sections = service.get_summary(user.id, paper_id)
    return SummaryResponse(
        parts=[_to_response(summary) for summary in summaries],
        sections=[SectionResponse.model_validate(section) for section in sections],
    )


@router.post("/papers/{paper_id}/summary")
def summarize(user: SignedInUser, paper_id: UUID, request: SummarizeRequest) -> SummaryPart:
    """Returns the saved part, or asks the AI model to write it."""
    return _to_response(service.summarize(user.id, paper_id, request.part, request.replace))


def _to_response(summary: Summary) -> SummaryPart:
    return SummaryPart(
        part=summary.part,
        items=summary.items,
        coverage=summary.coverage,
        model=summary.model,
        created_at=summary.created_at,
        is_outdated=summary.version != prompt.VERSION,
    )
