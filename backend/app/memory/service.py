"""Rules for the learning memory.

It is off until the user turns it on. While it is off, nothing new is saved and nothing saved
is used, but the user can still see and delete it. Only the user's own requests write to it:
no paper, chat or AI answer can.
"""

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.accounts.models import Profile
from app.concepts.models import Explanation
from app.core.errors import AppError
from app.core.security import sha256
from app.infrastructure.database import owner_session
from app.memory.models import ConceptStatus, MemoryNote

FRESH = timedelta(days=30)  # After this, "understood" is only a guess.
MAX_NOTES = 10  # They are sent with each new explanation, so they must stay short.


@dataclass(frozen=True)
class Style:
    """The notes that shape an explanation, and a short name for exactly these notes."""

    notes: tuple[str, ...] = ()
    name: str = ""


def needs_review(row: ConceptStatus) -> bool:
    return row.status == "understood" and datetime.now(UTC) - row.changed_at > FRESH


def get_statuses(user_id: UUID) -> list[ConceptStatus]:
    """What the app may use. Empty while the memory is off."""
    with owner_session(user_id) as db:
        return _list_statuses(db, user_id) if _is_on(db, user_id) else []


def get_style(user_id: UUID) -> Style:
    with owner_session(user_id) as db:
        notes = _list_notes(db, user_id) if _is_on(db, user_id) else []
    if not notes:
        return Style()
    texts = tuple(note.text for note in notes)
    return Style(texts, sha256(json.dumps(texts)).hex()[:16])


def get_everything(user_id: UUID) -> tuple[list[MemoryNote], list[ConceptStatus]]:
    """For the user to look at, also while the memory is off."""
    with owner_session(user_id) as db:
        return _list_notes(db, user_id), _list_statuses(db, user_id)


def save_status(user_id: UUID, key: str, status: str) -> None:
    changed = {"status": status, "changed_at": func.now()}
    with owner_session(user_id) as db:
        _require_on(db, user_id)
        db.execute(
            insert(ConceptStatus)
            .values(owner_id=user_id, key=key, **changed)
            .on_conflict_do_update(index_elements=["owner_id", "key"], set_=changed)
        )


def forget_status(user_id: UUID, key: str) -> None:
    with owner_session(user_id) as db:
        db.execute(
            delete(ConceptStatus).where(ConceptStatus.owner_id == user_id, ConceptStatus.key == key)
        )


def add_note(user_id: UUID, text: str) -> MemoryNote:
    with owner_session(user_id) as db:
        _require_on(db, user_id)
        notes = _list_notes(db, user_id)
        for note in notes:
            if note.text == text:
                return note
        if len(notes) >= MAX_NOTES:
            raise AppError(409, "TOO_MANY_NOTES", f"You can save up to {MAX_NOTES} notes.")
        note = MemoryNote(owner_id=user_id, text=text)
        db.add(note)
        _forget_personal_explanations(db, user_id)
        db.flush()
        return note


def change_note(user_id: UUID, note_id: UUID, text: str) -> MemoryNote:
    with owner_session(user_id) as db:
        _require_on(db, user_id)
        note = db.scalar(
            select(MemoryNote).where(MemoryNote.owner_id == user_id, MemoryNote.id == note_id)
        )
        if note is None:
            raise AppError(404, "NOTE_NOT_FOUND", "This note was deleted.")
        if note.text != text:
            note.text, note.changed_at = text, datetime.now(UTC)
            _forget_personal_explanations(db, user_id)
        return note


def delete_note(user_id: UUID, note_id: UUID) -> None:
    with owner_session(user_id) as db:
        db.execute(
            delete(MemoryNote).where(MemoryNote.owner_id == user_id, MemoryNote.id == note_id)
        )
        _forget_personal_explanations(db, user_id)


def reset(user_id: UUID) -> None:
    """Papers, study notes and chats are not part of the memory, so they stay."""
    with owner_session(user_id) as db:
        db.execute(delete(ConceptStatus).where(ConceptStatus.owner_id == user_id))
        db.execute(delete(MemoryNote).where(MemoryNote.owner_id == user_id))
        _forget_personal_explanations(db, user_id)


def _forget_personal_explanations(db: Session, user_id: UUID) -> None:
    """They were written with the old notes and may repeat what the user has just deleted."""
    db.execute(delete(Explanation).where(Explanation.owner_id == user_id, Explanation.style != ""))


def _is_on(db: Session, user_id: UUID) -> bool:
    return bool(db.scalar(select(Profile.memory_enabled).where(Profile.owner_id == user_id)))


def _require_on(db: Session, user_id: UUID) -> None:
    # The lock makes writers wait for each other, so the limit and the switch are respected.
    is_on = db.scalar(
        select(Profile.memory_enabled).where(Profile.owner_id == user_id).with_for_update()
    )
    if not is_on:
        raise AppError(409, "MEMORY_OFF", "Turn on the learning memory first.")


def _list_statuses(db: Session, user_id: UUID) -> list[ConceptStatus]:
    query = select(ConceptStatus).where(ConceptStatus.owner_id == user_id)
    return list(db.scalars(query.order_by(ConceptStatus.changed_at, ConceptStatus.key)))


def _list_notes(db: Session, user_id: UUID) -> list[MemoryNote]:
    query = select(MemoryNote).where(MemoryNote.owner_id == user_id)
    return list(db.scalars(query.order_by(MemoryNote.changed_at, MemoryNote.id)))
