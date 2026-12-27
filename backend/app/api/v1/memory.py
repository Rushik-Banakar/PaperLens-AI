"""See, change and delete what PaperLens remembers. Turning it on or off is part of /me."""

from uuid import UUID

from fastapi import APIRouter, status

from app.api.dependencies import SignedInUser
from app.graph import service as graph_service
from app.memory import service
from app.memory.schemas import MemoryResponse, NoteRequest, NoteResponse, RememberedConcept

router = APIRouter(prefix="/memory", tags=["memory"])


@router.get("")
def get_memory(user: SignedInUser) -> MemoryResponse:
    notes, statuses = service.get_everything(user.id)
    names = graph_service.load(user.id)[0].concepts if statuses else {}
    concepts = [
        RememberedConcept(
            key=row.key,
            # A concept that only a deleted paper knew has no nicer name any more.
            name=names[row.key].name if row.key in names else row.key,
            status=row.status,
            needs_review=service.needs_review(row),
            changed_at=row.changed_at,
        )
        for row in statuses
    ]
    concepts.sort(key=lambda c: (not c.needs_review, c.status != "learning", c.changed_at))
    return MemoryResponse(
        notes=[NoteResponse.model_validate(note) for note in notes], concepts=concepts
    )


@router.post("/notes", status_code=status.HTTP_201_CREATED)
def add_note(user: SignedInUser, request: NoteRequest) -> NoteResponse:
    return NoteResponse.model_validate(service.add_note(user.id, request.text))


@router.put("/notes/{note_id}")
def change_note(user: SignedInUser, note_id: UUID, request: NoteRequest) -> NoteResponse:
    return NoteResponse.model_validate(service.change_note(user.id, note_id, request.text))


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(user: SignedInUser, note_id: UUID) -> None:
    service.delete_note(user.id, note_id)


@router.post("/reset", status_code=status.HTTP_204_NO_CONTENT)
def reset(user: SignedInUser) -> None:
    """Deletes everything the memory holds. It cannot be undone."""
    service.reset(user.id)
