"""The user's notes, highlights and bookmarks."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.dependencies import SignedInUser
from app.notes import service
from app.notes.schemas import (
    CreateNoteRequest,
    NoteListResponse,
    NoteResponse,
    UpdateNoteRequest,
)

router = APIRouter(prefix="/notes", tags=["notes"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_note(user: SignedInUser, request: CreateNoteRequest) -> NoteResponse:
    return NoteResponse.model_validate(service.create_note(user.id, request))


@router.get("")
def list_notes(
    user: SignedInUser,
    paper_id: UUID | None = None,
    show: service.Show | None = None,
    search: Annotated[str, Query(max_length=200)] = "",
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> NoteListResponse:
    """Newest first. "written" shows only entries with the user's own text."""
    notes, total = service.list_notes(user.id, paper_id, show, search.strip(), limit, offset)
    return NoteListResponse(items=[NoteResponse.model_validate(n) for n in notes], total=total)


@router.patch("/{note_id}")
def update_note(user: SignedInUser, note_id: UUID, request: UpdateNoteRequest) -> NoteResponse:
    note = service.update_note(user.id, note_id, request.expected_revision, request.body)
    return NoteResponse.model_validate(note)


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(user: SignedInUser, note_id: UUID) -> None:
    service.delete_note(user.id, note_id)
