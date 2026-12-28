"""Rules for marked terms and their explanations."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai import gateway
from app.concepts import meanings, prompt
from app.concepts.models import Explanation, HiddenTerm
from app.concepts.passages import Passage, find_passages
from app.concepts.schemas import Depth, ExplainRequest
from app.concepts.terms import Lexicon, Mark, lexicon_for, mark_terms, simplify
from app.core.errors import AppError
from app.infrastructure.database import owner_session
from app.memory.service import get_style
from app.papers.models import Block, Paper
from app.papers.service import get_article, get_paper

MAX_LISTED = 500


def get_concepts(user_id: UUID, paper_id: UUID) -> tuple[list[Mark], list[Explanation]]:
    """Everything the reader needs to mark terms and open saved explanations at once."""
    blocks = _get_blocks(user_id, paper_id)[1]
    style = get_style(user_id)
    with owner_session(user_id) as db:
        hidden = db.scalars(
            select(HiddenTerm.term_key).where(
                HiddenTerm.owner_id == user_id, HiddenTerm.paper_id == paper_id
            )
        ).all()
        explanations = db.scalars(
            select(Explanation)
            .where(*_current(user_id, paper_id, style.name))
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
    style = get_style(user_id)
    if saved := _find_saved(user_id, paper.id, key, request.depth, style.name):
        return saved

    # Selected words can mean something else in every paper. Concepts do not.
    is_concept = request.position is None or lexicon.knows(request.term)
    if is_concept and _reuse(user_id, paper.id, term, key, request.depth, style.name):
        if saved := _find_saved(user_id, paper.id, key, request.depth, style.name):
            return saved
        raise _paper_not_found()

    busy = "Another explanation is still being written."
    with gateway.one_at_a_time(user_id, "explain", busy):
        # Perhaps the same explanation was made while this request was waiting.
        if saved := _find_saved(user_id, paper.id, key, request.depth, style.name):
            return saved
        lexicon.add(term, [term])  # So that unknown words are found in the paper too.
        passages = find_passages(blocks, lexicon, term, request.position)
        answer, model = gateway.ask(
            user_id,
            "explanation",
            prompt.instructions(request.depth, bool(style.notes)),
            prompt.content(term, paper.title, passages, style.notes),
            prompt.Answer,
        )
        explanation = Explanation(
            owner_id=user_id,
            paper_id=paper.id,
            term=term,
            term_key=key,
            depth=request.depth,
            version=prompt.VERSION,
            style=style.name,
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
            raise _paper_not_found() from None
        return explanation


def add_role(user_id: UUID, explanation_id: UUID) -> Explanation:
    """Ask what this paper uses the term for. Meanings that are used again do not say it."""
    explanation = _get(user_id, explanation_id)
    if explanation.role:
        return explanation
    paper, blocks = _get_blocks(user_id, explanation.paper_id)
    lexicon = lexicon_for(blocks)
    lexicon.add(explanation.term, [explanation.term])
    busy = "Another explanation is still being written."
    with gateway.one_at_a_time(user_id, "explain", busy):
        explanation = _get(user_id, explanation_id)
        passages = find_passages(blocks, lexicon, explanation.term, None)
        if explanation.role or not passages:
            return explanation
        answer, _ = gateway.ask(
            user_id,
            "explanation_role",
            prompt.role_instructions(explanation.depth),
            prompt.content(explanation.term, paper.title, passages),
            prompt.RoleAnswer,
        )
        with owner_session(user_id) as db:
            explanation = _find(db, user_id, explanation_id)
            for name, value in _check_role(answer, passages).items():
                setattr(explanation, name, value)
        return explanation


def report(user_id: UUID, explanation_id: UUID) -> None:
    """Stop using a wrong explanation. The next request makes a new one."""
    with owner_session(user_id) as db:
        explanation = _find(db, user_id, explanation_id)
        explanation.reported_at = explanation.reported_at or func.now()


def hide_term(user_id: UUID, paper_id: UUID, term: str) -> None:
    get_paper(user_id, paper_id)
    with owner_session(user_id) as db:
        db.execute(
            insert(HiddenTerm)
            .values(owner_id=user_id, paper_id=paper_id, term_key=simplify(term))
            .on_conflict_do_nothing()
        )


def _reuse(user_id: UUID, paper_id: UUID, term: str, key: str, depth: Depth, style: str) -> bool:
    """Save a meaning that is already known, without AI: from the list for everyone, or from
    another paper of this user. Returns whether there was one."""
    with owner_session(user_id) as db:
        same = [
            Explanation.owner_id == user_id,
            Explanation.term_key == key,
            Explanation.depth == depth,
        ]
        reported = select(Explanation.id).where(*same, Explanation.reported_at.isnot(None))
        if db.scalar(reported.limit(1)):
            return False  # The user called it wrong, so it must be a new one.
        # The list knows nothing about the notes that a user wrote for the AI.
        if known := None if style else meanings.find_meaning(key, depth):
            prerequisites = [item.model_dump() for item in known.prerequisites]
        else:
            known = db.scalar(
                select(Explanation)
                .where(*same, Explanation.version == prompt.VERSION, Explanation.style == style)
                .order_by(Explanation.created_at.desc())
                .limit(1)
            )
            if known is None:
                return False
            prerequisites = known.prerequisites
        copy = Explanation(
            owner_id=user_id,
            paper_id=paper_id,
            term=term,
            term_key=key,
            depth=depth,
            version=prompt.VERSION,
            style=style,
            definition=known.definition,
            example=known.example,
            prerequisites=prerequisites,
            role="",
            evidence=[],
            model=known.model,
        )
        try:
            with db.begin_nested():
                db.add(copy)
        except IntegrityError:
            pass  # A second request was faster, or the paper was deleted.
        return True


def _get(user_id: UUID, explanation_id: UUID) -> Explanation:
    with owner_session(user_id) as db:
        return _find(db, user_id, explanation_id)


def _find(db: Session, user_id: UUID, explanation_id: UUID) -> Explanation:
    explanation = db.scalar(
        select(Explanation).where(Explanation.owner_id == user_id, Explanation.id == explanation_id)
    )
    if explanation is None:
        raise AppError(404, "EXPLANATION_NOT_FOUND", "This explanation does not exist.")
    return explanation


def _paper_not_found() -> AppError:
    return AppError(404, "PAPER_NOT_FOUND", "This paper does not exist or was deleted.")


def _is_in(block: Block, words: str, term: str, lexicon: Lexicon) -> bool:
    """True for selected words, and for a marked term that is spelled differently there."""
    if " ".join(words.split()) in " ".join(block.text.split()):
        return True
    return any(found.term == term for found in lexicon.find(block.text))


def _check_role(answer: prompt.RoleAnswer, passages: list[Passage]) -> dict:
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


def _current(user_id: UUID, paper_id: UUID, style: str) -> list:
    return [
        Explanation.owner_id == user_id,
        Explanation.paper_id == paper_id,
        Explanation.version == prompt.VERSION,
        Explanation.style == style,
        Explanation.reported_at.is_(None),
    ]


def _find_saved(
    user_id: UUID, paper_id: UUID, key: str, depth: Depth, style: str
) -> Explanation | None:
    with owner_session(user_id) as db:
        return db.scalar(
            select(Explanation).where(
                *_current(user_id, paper_id, style),
                Explanation.term_key == key,
                Explanation.depth == depth,
            )
        )
