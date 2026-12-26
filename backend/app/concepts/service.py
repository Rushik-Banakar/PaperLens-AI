"""Rules for marked terms and their explanations."""

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.ai import gateway
from app.concepts import prompt
from app.concepts.models import Explanation, HiddenTerm
from app.concepts.passages import Passage, find_passages
from app.concepts.schemas import Depth, ExplainRequest
from app.concepts.terms import Lexicon, Mark, lexicon_for, mark_terms, simplify
from app.core.errors import AppError
from app.infrastructure.database import owner_session
from app.papers.models import Block, Paper
from app.papers.service import get_article, get_paper

MAX_LISTED = 500


def get_concepts(user_id: UUID, paper_id: UUID) -> tuple[list[Mark], list[Explanation]]:
    """Everything the reader needs to mark terms and open saved explanations at once."""
    blocks = _get_blocks(user_id, paper_id)[1]
    with owner_session(user_id) as db:
        hidden = db.scalars(
            select(HiddenTerm.term_key).where(
                HiddenTerm.owner_id == user_id, HiddenTerm.paper_id == paper_id
            )
        ).all()
        explanations = db.scalars(
            select(Explanation)
            .where(*_current(user_id, paper_id))
            .order_by(Explanation.created_at.desc())
            .limit(MAX_LISTED)
        ).all()
    return mark_terms(blocks, lexicon_for(blocks), set(hidden)), list(explanations)


def explain(user_id: UUID, request: ExplainRequest) -> Explanation:
    paper, blocks = _get_blocks(user_id, request.paper_id)
    lexicon = lexicon_for(blocks)
    term = lexicon.resolve(request.term)
    key = simplify(term) or term
    if request.position is not None:
        block = next((b for b in blocks if b.position == request.position), None)
        if block is None or not _is_in(block, request.term, term, lexicon):
            raise AppError(
                422, "PLACE_NOT_FOUND", "This passage is not in the paper. Reload the page."
            )
    if saved := _find_saved(user_id, paper.id, key, request.depth):
        return saved

    with _one_at_a_time(user_id):
        # Perhaps the same explanation was made while this request was waiting.
        if saved := _find_saved(user_id, paper.id, key, request.depth):
            return saved
        lexicon.add(term, [term])  # So that unknown words are found in the paper too.
        passages = find_passages(blocks, lexicon, term, request.position)
        answer, model = gateway.ask(
            user_id,
            "explanation",
            prompt.instructions(request.depth),
            prompt.content(term, paper.title, passages),
            prompt.Answer,
        )
        explanation = Explanation(
            owner_id=user_id,
            paper_id=paper.id,
            term=term,
            term_key=key,
            depth=request.depth,
            version=prompt.VERSION,
            definition=answer.definition,
            example=answer.example,
            prerequisites=[
                item.model_dump() for item in answer.prerequisites if simplify(item.term) != key
            ],
            model=model,
            **_check_role(answer, passages),
        )
        try:
            with owner_session(user_id) as db:
                db.add(explanation)
        except IntegrityError:  # The paper was deleted in the meantime.
            raise AppError(
                404, "PAPER_NOT_FOUND", "This paper does not exist or was deleted."
            ) from None
        return explanation


def report(user_id: UUID, explanation_id: UUID) -> None:
    """Stop using a wrong explanation. The next request makes a new one."""
    with owner_session(user_id) as db:
        explanation = db.scalar(
            select(Explanation).where(
                Explanation.owner_id == user_id, Explanation.id == explanation_id
            )
        )
        if explanation is None:
            raise AppError(404, "EXPLANATION_NOT_FOUND", "This explanation does not exist.")
        explanation.reported_at = explanation.reported_at or func.now()


def hide_term(user_id: UUID, paper_id: UUID, term: str) -> None:
    get_paper(user_id, paper_id)
    with owner_session(user_id) as db:
        db.execute(
            insert(HiddenTerm)
            .values(owner_id=user_id, paper_id=paper_id, term_key=simplify(term))
            .on_conflict_do_nothing()
        )


def _is_in(block: Block, words: str, term: str, lexicon: Lexicon) -> bool:
    """True for selected words, and for a marked term that is spelled differently there."""
    if " ".join(words.split()) in " ".join(block.text.split()):
        return True
    return any(found.term == term for found in lexicon.find(block.text))


def _check_role(answer: prompt.Answer, passages: list[Passage]) -> dict:
    """Keep a statement about the paper only if it names passages that we really sent."""
    numbers = sorted({n for n in answer.sources if 1 <= n <= len(passages)})
    if not answer.role or not numbers:
        return {"role": "", "evidence": []}
    evidence = [
        {
            "position": passage.position,
            "page": passage.page,
            "section": passage.section,
            "quote": passage.text[:200],
        }
        for passage in (passages[number - 1] for number in numbers)
    ]
    return {"role": answer.role, "evidence": evidence}


def _get_blocks(user_id: UUID, paper_id: UUID) -> tuple[Paper, list[Block]]:
    paper, rows = get_article(user_id, paper_id)
    return paper, [row[0] for row in rows]


def _current(user_id: UUID, paper_id: UUID) -> list:
    return [
        Explanation.owner_id == user_id,
        Explanation.paper_id == paper_id,
        Explanation.version == prompt.VERSION,
        Explanation.reported_at.is_(None),
    ]


def _find_saved(user_id: UUID, paper_id: UUID, key: str, depth: Depth) -> Explanation | None:
    with owner_session(user_id) as db:
        return db.scalar(
            select(Explanation).where(
                *_current(user_id, paper_id),
                Explanation.term_key == key,
                Explanation.depth == depth,
            )
        )


@contextmanager
def _one_at_a_time(user_id: UUID) -> Iterator[Session]:
    """Let each user generate one explanation at a time.

    So two requests for the same term never use the free quota twice, and nobody can get
    past the daily limit with many requests at once. The database releases the lock when
    the transaction ends, even after a crash.
    """
    with owner_session(user_id) as db:
        db.execute(text("SET LOCAL lock_timeout = '15s'"))
        try:
            db.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:name, 0))"),
                {"name": f"explain:{user_id}"},
            )
        except OperationalError:
            raise AppError(
                429, "AI_BUSY", "Another explanation is still being written.", retry_after=5
            ) from None
        yield db
