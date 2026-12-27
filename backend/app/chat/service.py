"""Rules for conversations: ask, list, open and delete."""

import logging
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.accounts.service import get_level
from app.ai import gateway
from app.chat import prompt
from app.chat.models import Conversation, Turn
from app.chat.schemas import AskRequest
from app.core.errors import AppError
from app.infrastructure.database import owner_session
from app.papers.models import Paper
from app.papers.service import get_article, get_paper
from app.search.indexer import VERSION as INDEX_VERSION
from app.search.service import check_indexed

if TYPE_CHECKING:
    from app.chat.flow import Context

HISTORY_TURNS = 3
MAX_TURNS = 100  # Per conversation.
MAX_LISTED = 100
# An answer takes at most about a minute. After this time, its server must have crashed.
ABANDONED = timedelta(minutes=3)

logger = logging.getLogger(__name__)


@dataclass
class Job:
    """An accepted question, ready to be answered."""

    turn: Turn
    context: "Context"

    @property
    def stop(self) -> threading.Event:
        return self.context.stop


def list_conversations(user_id: UUID, paper_id: UUID) -> list[Conversation]:
    get_paper(user_id, paper_id)
    with owner_session(user_id) as db:
        return list(
            db.scalars(
                select(Conversation)
                .where(Conversation.owner_id == user_id, Conversation.paper_id == paper_id)
                .order_by(Conversation.updated_at.desc(), Conversation.id)
                .limit(MAX_LISTED)
            )
        )


def get_conversation(user_id: UUID, conversation_id: UUID) -> tuple[Conversation, list[Turn]]:
    with owner_session(user_id) as db:
        conversation = _find(db, user_id, conversation_id)
        _give_up_abandoned(db, conversation.id)
        turns = db.scalars(
            select(Turn).where(Turn.conversation_id == conversation.id).order_by(Turn.number)
        ).all()
    return conversation, list(turns)


def delete_conversation(user_id: UUID, conversation_id: UUID) -> None:
    with owner_session(user_id) as db:
        db.delete(_find(db, user_id, conversation_id, lock=True))


def accept(user_id: UUID, paper_id: UUID, request: AskRequest) -> Job:
    """Check and save a question. Every problem that we can know in advance appears here."""
    gateway.check_allowed(user_id)
    paper, rows = get_article(user_id, paper_id)
    check_indexed(paper)
    blocks = [row[0] for row in rows]
    selected = request.passage.model_dump() if request.passage else None
    if selected:
        block = next((b for b in blocks if b.position == selected["position"]), None)
        words = " ".join(selected["quote"].split())
        if block is None or words not in " ".join((block.text or block.caption).split()):
            raise AppError(
                422, "PLACE_NOT_FOUND", "This passage is not in the paper. Reload the page."
            )

    try:
        with owner_session(user_id) as db:
            turn, history = _save_question(db, user_id, paper_id, request, selected)
            other_papers = {}
            if request.mode == "sources":
                rows = db.execute(
                    select(Paper.id, Paper.title).where(
                        Paper.owner_id == user_id,
                        Paper.id != paper_id,
                        Paper.indexed_version == INDEX_VERSION,
                    )
                )
                other_papers = {row.id: row.title for row in rows}
    except IntegrityError:  # Another request with this ID, or the paper was just deleted.
        raise AppError(409, "TRY_AGAIN", "Something changed in the meantime. Try again.") from None
    from app.chat.flow import Context  # A slow import, so not at the start.

    level = get_level(user_id)
    context = Context(user_id, level, paper, blocks, other_papers, history, selected, request.mode)
    return Job(turn, context)


def answer(job: Job) -> Iterator[dict]:
    """Answer an accepted question. Yields events for the browser.

    If the browser goes away, this generator is closed. The part that was already written
    is then saved as "stopped".
    """
    from app.chat.flow import FLOW

    turn, context = job.turn, job.context
    status = "stopped"  # Unless we get to the end.
    try:
        yield {"type": "accepted", "turn": turn}
        state = {
            "question": turn.question,
            "query": _first_query(turn, context),
            "rephrased": False,
        }
        for kind, value in FLOW.stream(
            state, context=context, stream_mode=["custom", "values"], config={"recursion_limit": 10}
        ):
            if kind == "custom":
                yield value
            else:
                state = value
        turn.answer, turn.sources = state["answer"], state["sources"]
        turn.follow_ups, turn.model = state["follow_ups"], state["model"]
        turn.problem = state.get("notice")
        if not context.stop.is_set():
            status = "complete" if state["found"] else "not_found"
    except AppError as error:
        status, turn.problem = "failed", error.message
    except Exception:
        logger.exception("Turn %s failed", turn.id)
        status, turn.problem = "failed", "Something went wrong. Please try again."
    finally:
        turn.status = status
        if status in ("stopped", "failed") and not turn.answer:
            # No sources were checked for this part, so it must not show any.
            turn.answer = prompt.without_marks(context.reader.answer)
        _save_answer(turn)
    yield {"type": "done", "turn": turn}


def _first_query(turn: Turn, context: "Context") -> str:
    """A follow-up like "Why?" is only clear together with the question before it."""
    before = [context.history[-1]["question"]] if context.history else []
    selected = [context.selected["quote"][:300]] if context.selected else []
    return "\n".join(before + selected + [turn.question])


def _save_question(
    db: Session, user_id: UUID, paper_id: UUID, request: AskRequest, selected: dict | None
) -> tuple[Turn, list[dict]]:
    if request.conversation_id is None:
        conversation = Conversation(
            owner_id=user_id, paper_id=paper_id, title=_shorten(request.question, 80)
        )
        db.add(conversation)
        db.flush()
    else:
        # The lock lets only one question at a time into a conversation.
        conversation = _find(db, user_id, request.conversation_id, lock=True)
        if conversation.paper_id != paper_id:
            raise _not_found()
        conversation.updated_at = func.now()
    _give_up_abandoned(db, conversation.id)
    turns = db.scalars(
        select(Turn).where(Turn.conversation_id == conversation.id).order_by(Turn.number)
    ).all()
    if any(turn.status == "writing" for turn in turns):
        raise AppError(
            409, "STILL_WRITING", "The previous answer is still being written.", retry_after=5
        )
    last = turns[-1] if turns else None
    earlier = turns
    if last and last.id == request.id:  # A new answer for the last question.
        turn, earlier = last, turns[:-1]
    else:
        if len(turns) >= MAX_TURNS:
            raise AppError(
                409, "CONVERSATION_FULL", "This conversation is very long. Start a new one."
            )
        turn = Turn(
            id=request.id,
            owner_id=user_id,
            conversation_id=conversation.id,
            number=last.number + 1 if last else 1,
        )
        db.add(turn)
    turn.question, turn.passage, turn.mode = request.question, selected, request.mode
    turn.status, turn.answer, turn.sources, turn.follow_ups = "writing", "", [], []
    turn.problem = turn.model = None
    turn.started_at = func.now()
    db.flush()
    db.refresh(turn)
    history = [
        {
            "question": _shorten(old.question, 300),
            "answer": _shorten(prompt.without_marks(old.answer), 600),
        }
        for old in earlier
        if old.status in ("complete", "not_found")
    ]
    return turn, history[-HISTORY_TURNS:]


def _save_answer(turn: Turn) -> None:
    """Does nothing if the conversation was deleted in the meantime."""
    fields = ("status", "answer", "sources", "follow_ups", "problem", "model")
    with owner_session(turn.owner_id) as db:
        db.execute(
            update(Turn)
            .where(Turn.id == turn.id, Turn.started_at == turn.started_at)
            .values({name: getattr(turn, name) for name in fields})
        )


def _give_up_abandoned(db: Session, conversation_id: UUID) -> None:
    db.execute(
        update(Turn)
        .where(
            Turn.conversation_id == conversation_id,
            Turn.status == "writing",
            Turn.started_at < func.now() - ABANDONED,
        )
        .values(status="stopped")
    )


def _find(db: Session, user_id: UUID, conversation_id: UUID, lock: bool = False) -> Conversation:
    query = select(Conversation).where(
        Conversation.owner_id == user_id, Conversation.id == conversation_id
    )
    conversation = db.scalar(query.with_for_update() if lock else query)
    if conversation is None:
        raise _not_found()
    return conversation


def _not_found() -> AppError:
    return AppError(
        404, "CONVERSATION_NOT_FOUND", "This conversation does not exist or was deleted."
    )


def _shorten(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"
