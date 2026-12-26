"""Rules for the figure explorer. An analysis is written when the user asks for it, and saved."""

import re
from dataclasses import dataclass
from typing import TypeVar
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from app.accounts.service import get_level
from app.ai import gateway
from app.ai.answers import Answer
from app.chat.prompt import READERS
from app.concepts.passages import Passage
from app.core.errors import AppError
from app.figures import prompt
from app.figures.finder import (
    Equation,
    Figure,
    find_equations,
    find_figures,
    find_mentions,
)
from app.figures.models import FigureAnalysis, FigureQuestion
from app.figures.schemas import Analysis, FigureAnswer, Finding, Part
from app.infrastructure.database import owner_session
from app.papers.models import Block, Paper
from app.papers.service import get_article, get_picture
from app.search.context import as_json, find_context, place_of

TIMEOUT = 30
PATIENCE = 45  # Seconds to wait for the model that can see, when its free quota is used up.
MAX_TOKENS = 1600
TABLE_LENGTH = 3000
NEAR = 2  # Blocks before and after. The mentions of a figure are usually more useful.
EARLIER = 3  # Questions that a new question can refer to.
NEEDS_PICTURE = "One has to see the picture to answer this. Please ask again in a minute."
BUSY = "Another figure is still being explained."
AnswerType = TypeVar("AnswerType", bound=Answer)
ESTIMATE = re.compile(
    r"(?:\b(?:about|around|roughly|approximately|nearly|almost)|[~≈])\s*\$?\d", re.I
)
NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")


@dataclass(frozen=True)
class Details:
    mentions: list[Passage]
    analysis: FigureAnalysis | None
    equations: list[Equation]
    questions: list[FigureQuestion]


def list_figures(
    user_id: UUID, paper_id: UUID
) -> tuple[Paper, list[tuple[Figure, dict[str, int] | None]]]:
    """The figures with the size of their pictures."""
    paper, rows = get_article(user_id, paper_id)
    sizes = {b.position: {"width": width, "height": height} for b, width, height in rows if width}
    figures = find_figures([row[0] for row in rows], set(sizes))
    return paper, [(figure, sizes.get(figure.block.position)) for figure in figures]


def get_details(user_id: UUID, paper_id: UUID, position: int) -> Details:
    _, blocks, figure = _find_figure(user_id, paper_id, position)
    analysis = _find_saved(user_id, paper_id, position)
    return Details(
        mentions=find_mentions(blocks, figure),
        analysis=analysis,
        equations=_related_equations(blocks, figure, analysis) if analysis else [],
        questions=_find_questions(user_id, paper_id, position),
    )


def analyze(
    user_id: UUID, paper_id: UUID, position: int, replace: bool
) -> tuple[FigureAnalysis, list[Equation]]:
    paper, blocks, figure = _find_figure(user_id, paper_id, position)
    before = _find_saved(user_id, paper_id, position)
    if before and not replace:
        return before, _related_equations(blocks, figure, before)
    with gateway.one_at_a_time(user_id, "figure", BUSY):
        # Perhaps the same figure was explained while this request was waiting.
        saved = _find_saved(user_id, paper_id, position)
        if not saved or (replace and before and saved.created_at == before.created_at):
            gateway.check_allowed(user_id)
            passages = _find_passages(user_id, paper, blocks, figure, figure.caption)
            answer, model, saw_it = _ask(
                user_id, paper, figure, passages, prompt.ANALYZE, prompt.AnalysisAnswer
            )
            content = _check(answer, figure, passages, saw_it)
            saved = _save(user_id, paper_id, position, content, model)
    return saved, _related_equations(blocks, figure, saved)


def ask(user_id: UUID, paper_id: UUID, position: int, question: str) -> FigureQuestion:
    paper, blocks, figure = _find_figure(user_id, paper_id, position)
    with gateway.one_at_a_time(user_id, "figure", BUSY):
        gateway.check_allowed(user_id)
        passages = _find_passages(user_id, paper, blocks, figure, question)
        earlier = [
            {"question": old.question, "answer": old.answer["text"]}
            for old in _find_questions(user_id, paper_id, position)[-EARLIER:]
            # A wrong guess about a picture would lead to more wrong answers.
            if old.answer["from_picture"] or figure.block.kind == "table"
        ]
        more = {"earlier": earlier, "question": question}
        answer, model, saw_it = _ask(
            user_id, paper, figure, passages, prompt.ANSWER, prompt.QuestionAnswer, more
        )
        numbers = {n for n in answer.sources if isinstance(n, int)}
        places = [place_of(number, passages) for number in sorted(numbers)]
        if answer.needs_picture and not saw_it and figure.block.kind == "figure":
            answer.answer, places = NEEDS_PICTURE, []
        content = FigureAnswer(
            text=answer.answer,
            from_picture=saw_it,
            is_confirmed=_is_confirmed(answer.answer, figure, passages),
            places=[place for place in places if place],
        )
        row = FigureQuestion(
            owner_id=user_id,
            paper_id=paper_id,
            position=position,
            question=question,
            answer=content.model_dump(),
            model=model,
        )
        try:
            with owner_session(user_id) as db:
                db.add(row)
                db.flush()
                db.refresh(row)
                db.expunge(row)
        except IntegrityError:
            raise _paper_not_found() from None
        return row


# --- The request


def _ask(
    user_id: UUID,
    paper: Paper,
    figure: Figure,
    passages: list[Passage],
    task: str,
    answer_type: type[AnswerType],
    more: dict | None = None,
) -> tuple[AnswerType, str, bool]:
    """Returns the answer, the model, and whether the model has seen the picture."""
    try:
        picture = get_picture(user_id, paper.id, figure.block.position)
    except AppError:
        picture = None
    reader = READERS[get_level(user_id)]
    about = {"caption": figure.caption[:1500]}
    if figure.part:
        about["note"] = f"The caption is for several pictures. This is number {figure.part}."
    if figure.block.kind == "table":
        about["table_text"] = figure.block.text[:TABLE_LENGTH]
    with_picture = prompt.instructions(task, reader, has_picture=True)
    answer, model = gateway.ask(
        user_id,
        "figure",
        prompt.instructions(task, reader, has_picture=False),
        as_json(paper.title, passages, **about, **(more or {})),
        answer_type,
        timeout=TIMEOUT,
        max_tokens=MAX_TOKENS,
        picture=gateway.Picture(picture, with_picture, PATIENCE) if picture else None,
    )
    return answer, model, picture is not None and gateway.can_see(model)


def _find_passages(
    user_id: UUID, paper: Paper, blocks: list[Block], figure: Figure, query: str
) -> list[Passage]:
    mentions = find_mentions(blocks, figure)
    query = query or f"{figure.section} {figure.block.text[:200]}"
    return find_context(user_id, paper, blocks, figure.block, query[:500], NEAR, mentions)


# --- Checking the answer


def _check(
    answer: prompt.AnalysisAnswer, figure: Figure, passages: list[Passage], saw_it: bool
) -> Analysis:
    findings = [
        Finding(text=text, is_confirmed=_is_confirmed(text, figure, passages))
        for text in answer.findings[:6]
        if text
    ]
    if not saw_it:  # Then a number from nowhere is invented.
        findings = [finding for finding in findings if finding.is_confirmed is not False]
    parts = {
        part.name.lower(): Part(
            name=part.name, role=part.role, place=place_of(part.source, passages)
        )
        for part in answer.parts[:10]
        if part.name and part.role
    }
    return Analysis(
        kind="table" if figure.block.kind == "table" else answer.kind,
        from_picture=saw_it,
        overview=answer.overview,
        purpose=answer.purpose,
        how_to_read=answer.how_to_read,
        unreadable=answer.unreadable if saw_it else "",
        parts=list(parts.values()),
        findings=findings,
        concepts=[concept for concept in answer.concepts if concept][:5],
    )


def _is_confirmed(text: str, figure: Figure, passages: list[Passage]) -> bool | None:
    """Can we find all its numbers in the paper's text? The model may have misread a picture."""
    numbers = _numbers(text.replace(figure.label, "") if figure.label else text)
    if not numbers:
        return None
    if ESTIMATE.search(text):  # Read from the height of a bar or a line.
        return False
    sources = [figure.caption, figure.block.text, *(passage.text for passage in passages)]
    return numbers <= set().union(*map(_numbers, sources))


def _numbers(text: str) -> set[float]:
    return {float(number.replace(",", "")) for number in NUMBER.findall(text)}


def _related_equations(
    blocks: list[Block], figure: Figure, analysis: FigureAnalysis
) -> list[Equation]:
    """Equations from the sections that explain the figure."""
    parts = Analysis.model_validate(analysis.content).parts
    return find_equations(
        blocks, {figure.section, *(part.place.section for part in parts if part.place)}
    )


# --- The database


def _find_figure(user_id: UUID, paper_id: UUID, position: int) -> tuple[Paper, list[Block], Figure]:
    paper, rows = get_article(user_id, paper_id)
    blocks = [row[0] for row in rows]
    figures = find_figures(blocks, {block.position for block, width, _ in rows if width})
    figure = next((f for f in figures if f.block.position == position), None)
    if figure is None:
        raise AppError(404, "FIGURE_NOT_FOUND", "This figure does not exist. Reload the page.")
    return paper, blocks, figure


def _find_saved(user_id: UUID, paper_id: UUID, position: int) -> FigureAnalysis | None:
    with owner_session(user_id) as db:
        return db.scalar(
            select(FigureAnalysis).where(
                FigureAnalysis.owner_id == user_id,
                FigureAnalysis.paper_id == paper_id,
                FigureAnalysis.position == position,
            )
        )


def _find_questions(user_id: UUID, paper_id: UUID, position: int) -> list[FigureQuestion]:
    with owner_session(user_id) as db:
        return list(
            db.scalars(
                select(FigureQuestion)
                .where(
                    FigureQuestion.owner_id == user_id,
                    FigureQuestion.paper_id == paper_id,
                    FigureQuestion.position == position,
                )
                .order_by(FigureQuestion.created_at, FigureQuestion.id)
            )
        )


def _save(
    user_id: UUID, paper_id: UUID, position: int, content: Analysis, model: str
) -> FigureAnalysis:
    """The old text is only replaced now, when the new one is complete."""
    values = {
        "content": content.model_dump(),
        "model": model,
        "version": prompt.VERSION,
        "created_at": func.clock_timestamp(),
    }
    key = {"owner_id": user_id, "paper_id": paper_id, "position": position}
    try:
        with owner_session(user_id) as db:
            query = (
                insert(FigureAnalysis)
                .values(id=uuid4(), **key, **values)
                .on_conflict_do_update(constraint="uq_figure_analyses", set_=values)
                .returning(FigureAnalysis)
            )
            return db.scalars(query).one()
    except IntegrityError:
        raise _paper_not_found() from None


def _paper_not_found() -> AppError:
    """The paper was deleted while the AI was writing."""
    return AppError(404, "PAPER_NOT_FOUND", "This paper does not exist or was deleted.")
