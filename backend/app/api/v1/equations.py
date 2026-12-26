"""Explanations, derivations and worked examples of the equations in a paper."""

from uuid import UUID

from fastapi import APIRouter

from app.api.dependencies import SignedInUser
from app.equations import prompt, service
from app.equations.models import EquationPart
from app.equations.schemas import (
    CalculateRequest,
    Derivation,
    EquationResponse,
    Example,
    ExampleStep,
    Explanation,
    PartResponse,
    WriteRequest,
)

router = APIRouter(prefix="/papers/{paper_id}/equations/{position}", tags=["equations"])
CONTENTS = {"explanation": Explanation, "derivation": Derivation, "example": Example}


@router.get("")
def get_equation(user: SignedInUser, paper_id: UUID, position: int) -> EquationResponse:
    """The parts that were already written."""
    parts = service.get_parts(user.id, paper_id, position)
    return EquationResponse(parts=[_to_response(part) for part in parts])


@router.post("")
def write(user: SignedInUser, paper_id: UUID, position: int, request: WriteRequest) -> PartResponse:
    """Returns the saved part, or asks the AI model to write it."""
    part = service.write(user.id, paper_id, position, request.part, request.replace)
    return _to_response(part)


@router.post("/calculate")
def calculate(
    user: SignedInUser, paper_id: UUID, position: int, request: CalculateRequest
) -> list[ExampleStep]:
    """The worked example with the user's own numbers. Nothing is sent to the AI."""
    return service.recalculate(user.id, paper_id, position, request.inputs)


def _to_response(part: EquationPart) -> PartResponse:
    return PartResponse(
        part=part.part,
        content=CONTENTS[part.part].model_validate(part.content),
        model=part.model,
        created_at=part.created_at,
        is_outdated=part.version != prompt.VERSION,
    )
