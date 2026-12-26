"""Rules for notes, highlights and bookmarks."""

from typing import Literal
from uuid import UUID

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.infrastructure.database import owner_session
from app.notes.models import Note
from app.notes.schemas import CreateNoteRequest
from app.papers.models import Block, Paper

MAX_NOTES_PER_PAPER = 500  # The reader loads all of them at once.
BOOKMARK_QUOTE_LENGTH = 200

Show = Literal["written", "highlight", "bookmark"]


def create_note(user_id: UUID, request: CreateNoteRequest) -> Note:
    with owner_session(user_id) as db:
        note = Note(owner_id=user_id, kind=request.kind, body=request.body)
        if request.paper_id is not None:
            # The lock lets only one request at a time add something to this paper.
            query = select(Paper).where(Paper.owner_id == user_id, Paper.id == request.paper_id)
            paper = db.scalar(query.with_for_update())
            if paper is None:
                raise AppError(404, "PAPER_NOT_FOUND", "This paper does not exist or was deleted.")
            note.paper_id, note.paper_title = paper.id, paper.title
        if request.position is not None:
            if existing := _find_same_place(db, user_id, request):
                return existing
            _add_place(db, note, request)
        count = select(func.count()).where(
            Note.owner_id == user_id, Note.paper_id.is_not_distinct_from(request.paper_id)
        )
        if db.scalar(count) >= MAX_NOTES_PER_PAPER:
            raise AppError(409, "TOO_MANY_NOTES", "There are too many notes. Delete some first.")
        db.add(note)
        db.flush()
        return note


def list_notes(
    user_id: UUID, paper_id: UUID | None, show: Show | None, search: str, limit: int, offset: int
) -> tuple[list[Note], int]:
    conditions = [Note.owner_id == user_id]
    if paper_id:
        conditions.append(Note.paper_id == paper_id)
    if show == "written":
        conditions.append(Note.body != "")
    elif show:
        conditions.append(Note.kind == show)
    if search:
        columns = (Note.body, Note.quote, Note.paper_title, Note.section)
        conditions.append(or_(*(c.icontains(search, autoescape=True) for c in columns)))
    with owner_session(user_id) as db:
        total = db.scalar(select(func.count()).select_from(Note).where(*conditions))
        notes = db.scalars(
            select(Note)
            .where(*conditions)
            .order_by(Note.updated_at.desc(), Note.id)
            .limit(limit)
            .offset(offset)
        ).all()
    return list(notes), total


def update_note(user_id: UUID, note_id: UUID, expected_revision: int, body: str) -> Note:
    with owner_session(user_id) as db:
        note = db.scalar(
            select(Note).where(Note.owner_id == user_id, Note.id == note_id).with_for_update()
        )
        if note is None:
            raise _not_found()
        if note.revision != expected_revision:
            raise AppError(
                409, "VERSION_CONFLICT", "This note was changed elsewhere. Reload and try again."
            )
        if note.kind == "note" and not body:
            raise AppError(422, "EMPTY_NOTE", "A note cannot be empty. Delete it instead.")
        note.body = body
        note.revision += 1
        note.updated_at = func.now()
        db.flush()
        db.refresh(note)
        return note


def delete_note(user_id: UUID, note_id: UUID) -> None:
    with owner_session(user_id) as db:
        result = db.execute(delete(Note).where(Note.owner_id == user_id, Note.id == note_id))
        if result.rowcount == 0:
            raise _not_found()


def _find_same_place(db: Session, user_id: UUID, request: CreateNoteRequest) -> Note | None:
    """A double click must not save the same thing twice."""
    if request.body:
        return None
    return db.scalar(
        select(Note)
        .where(
            Note.owner_id == user_id,
            Note.paper_id == request.paper_id,
            Note.kind == request.kind,
            Note.position == request.position,
            Note.start_offset.is_not_distinct_from(request.start_offset),
            Note.end_offset.is_not_distinct_from(request.end_offset),
        )
        .limit(1)
    )


def _add_place(db: Session, note: Note, request: CreateNoteRequest) -> None:
    """Take the words from our own copy of the article, not from the browser."""
    here = (Block.owner_id == note.owner_id) & (Block.paper_id == note.paper_id)
    block = db.scalar(select(Block).where(here, Block.position == request.position))
    end = request.end_offset or 0
    if block is None or end > len(block.text):
        raise AppError(422, "PLACE_NOT_FOUND", "This passage is not in the paper. Reload the page.")
    if request.kind == "highlight":
        note.quote = block.text[request.start_offset : end]
    else:
        note.quote = (block.text or block.caption)[:BOOKMARK_QUOTE_LENGTH]
    note.position, note.page = block.position, block.page
    note.start_offset, note.end_offset = request.start_offset, request.end_offset
    heading = (
        select(Block.text)
        .where(here, Block.kind == "heading", Block.position <= block.position)
        .order_by(Block.position.desc())
        .limit(1)
    )
    note.section = (db.scalar(heading) or "")[:300]


def _not_found() -> AppError:
    return AppError(404, "NOTE_NOT_FOUND", "This note does not exist or was deleted.")
