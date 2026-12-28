"""Rules for Research-to-Code. Every part is written when the user asks for it, and saved."""

import logging
from collections.abc import Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from app.accounts.service import get_level
from app.ai import gateway
from app.chat.prompt import READERS
from app.core.errors import AppError
from app.figures.finder import find_equations, find_figures
from app.guides import checker, prompt
from app.guides.models import CodePart
from app.guides.repositories import find_repositories
from app.guides.schemas import (
    CodeMistake,
    CodeSource,
    Guide,
    RelatedEquation,
    RelatedFigure,
    Repositories,
    Roadmap,
    Step,
    Validation,
)
from app.infrastructure.database import owner_session
from app.papers.models import Block, Paper
from app.papers.service import get_article
from app.search.context import as_json
from app.search.service import check_indexed, find_for_topics

if TYPE_CHECKING:
    from app.guides import flow

MAX_CHARACTERS = 10_000  # Of all passages in one request: about 2,500 tokens.
MAX_STEPS = 12  # Together with the ones that the user adds.
TIMEOUT = 30
PATIENCE = 65  # See flow.py.
BUSY = "Another part is still being written."

logger = logging.getLogger(__name__)


@dataclass
class Job:
    """An accepted request for a guide."""

    context: "flow.Context"
    blocks: list[Block]
    with_picture: set[int]
    part: str
    before: CodePart | None

    @property
    def stop(self):
        return self.context.stop


def get_all(user_id: UUID, paper_id: UUID) -> tuple[Paper, list[CodePart]]:
    paper, _ = get_article(user_id, paper_id)
    with owner_session(user_id) as db:
        parts = db.scalars(
            select(CodePart)
            .where(CodePart.owner_id == user_id, CodePart.paper_id == paper_id)
            .order_by(CodePart.created_at)
        ).all()
    return paper, list(parts)


def write_roadmap(user_id: UUID, paper_id: UUID, replace: bool) -> CodePart:
    """A new roadmap has other steps, so the guides to the old ones are deleted with it."""

    def write(paper: Paper) -> tuple[Roadmap, str]:
        passages = find_for_topics(user_id, paper.id, prompt.ROADMAP_QUERIES, MAX_CHARACTERS)
        answer, model = gateway.ask(
            user_id,
            "code_roadmap",
            prompt.ROADMAP.format(reader=READERS[get_level(user_id)]),
            as_json(paper.title, passages),
            prompt.RoadmapAnswer,
            timeout=TIMEOUT,
            patience=PATIENCE,
            best_only=True,
        )
        if not answer.steps:
            raise AppError(
                409, "NOTHING_TO_BUILD", "The AI found no method in this paper to write as code."
            )
        roadmap = prompt.check_roadmap(answer, passages)
        if not roadmap.steps:
            raise _nothing_written()
        return roadmap, model

    return _write(user_id, paper_id, "roadmap", replace, write)


def write_validation(user_id: UUID, paper_id: UUID, replace: bool) -> CodePart:
    def write(paper: Paper) -> tuple[Validation, str]:
        passages = find_for_topics(user_id, paper.id, prompt.VALIDATE_QUERIES, MAX_CHARACTERS)
        answer, model = gateway.ask(
            user_id,
            "code_validation",
            prompt.VALIDATE.format(reader=READERS[get_level(user_id)]),
            as_json(paper.title, passages),
            prompt.ValidationAnswer,
            timeout=TIMEOUT,
            max_tokens=1500,
            patience=PATIENCE,
            best_only=True,
        )
        validation = prompt.check_validation(answer, passages)
        if not validation.experiments:
            raise _nothing_written()
        return validation, model

    return _write(user_id, paper_id, "validation", replace, write)


def add_step(user_id: UUID, paper_id: UUID, title: str) -> CodePart:
    """Something that the user wants to build, but that is not in the roadmap."""
    with gateway.one_at_a_time(user_id, "code", BUSY):
        saved, roadmap = _get_roadmap(user_id, paper_id)
        title = " ".join(title.split())
        key = prompt.to_key(title)
        if any(step.key == key for step in roadmap.steps):
            raise AppError(409, "STEP_EXISTS", "This step is already there.")
        if len(roadmap.steps) >= MAX_STEPS:
            raise AppError(409, "TOO_MANY_STEPS", f"There can be at most {MAX_STEPS} steps.")
        roadmap.steps.append(Step(key=key, title=title, text="", places=[], is_own=True))
        with owner_session(user_id) as db:
            row = db.scalar(
                select(CodePart).where(CodePart.owner_id == user_id, CodePart.id == saved.id)
            )
            if row is None:
                raise _paper_not_found()
            row.content = roadmap.model_dump()
        return row


def look_for_repositories(user_id: UUID, paper_id: UUID) -> CodePart:
    paper, rows = get_article(user_id, paper_id)
    items = find_repositories([row[0] for row in rows], paper.arxiv_id)
    return _save(user_id, paper_id, "repositories", Repositories(items=items), None)


# --- Guides


def accept(user_id: UUID, paper_id: UUID, step_key: str) -> Job:
    """Every problem that we can know in advance appears here."""
    from app.guides import flow  # A slow import, so not at the start.

    gateway.check_allowed(user_id)
    paper, rows = get_article(user_id, paper_id)
    check_indexed(paper)
    _, roadmap = _get_roadmap(user_id, paper_id)
    step = next((step for step in roadmap.steps if step.key == step_key), None)
    if step is None:
        raise AppError(404, "STEP_NOT_FOUND", "This step does not exist. Reload the page.")
    part = f"guide:{step.key}"
    return Job(
        context=flow.Context(user_id, get_level(user_id), paper, step.title, step.text),
        blocks=[row[0] for row in rows],
        with_picture={block.position for block, width, _ in rows if width},
        part=part,
        before=_find_saved(user_id, paper_id, part),
    )


def write_guide(job: Job, replace: bool) -> Iterator[dict]:
    """Yields events for the browser. If the browser goes away, nothing is saved."""
    from app.guides import flow

    context = job.context
    user_id, paper_id = context.user_id, context.paper.id
    try:
        with gateway.one_at_a_time(user_id, "code", BUSY):
            # Perhaps the same guide was written while this request was waiting.
            saved = _find_saved(user_id, paper_id, job.part)
            if saved and (not replace or not job.before or saved.id != job.before.id):
                yield {"type": "done", "guide": saved}
                return
            state: flow.State = {}
            for kind, value in flow.FLOW.stream(
                {},
                context=context,
                stream_mode=["custom", "values"],
                config={"recursion_limit": 15},
            ):
                if kind == "custom":
                    yield value
                else:
                    state = value
            context.go_on()
            guide = _to_guide(state, job)
            yield {
                "type": "done",
                "guide": _save(user_id, paper_id, job.part, guide, state["model"]),
            }
    except flow.Stopped:
        return
    except AppError as error:
        yield {"type": "failed", "code": error.code, "message": error.message}
    except Exception:
        logger.exception("Guide %s for paper %s failed", job.part, paper_id)
        message = "Something went wrong. Please try again."
        yield {"type": "failed", "code": "INTERNAL_ERROR", "message": message}


def _to_guide(state: "flow.State", job: Job) -> Guide:
    """Everything the AI wrote is checked here. Places come only from passages that we sent."""
    passages, plan = state["passages"], state["plan"]
    code, numbers = checker.check_marks(
        state["code"], [f"{hit.section} {hit.text}" for hit in passages]
    )
    symbols = prompt.check_symbols(plan.symbols, passages)
    overview = prompt.to_statement(plan.overview, passages)
    steps = [prompt.to_statement(step, passages) for step in plan.steps]
    sources = [
        CodeSource(
            number=n,
            section=passages[n - 1].section,
            page=passages[n - 1].page,
            position=passages[n - 1].position,
            quote=passages[n - 1].text[:200],
        )
        for n in numbers
    ]
    places = [*overview.places, *(place for step in steps for place in step.places), *sources]
    sections = {place.section for place in places}
    figures = find_figures(job.blocks, job.with_picture)
    return Guide(
        overview=overview,
        steps=[step for step in steps if step.text][:8],
        pseudocode=[line.rstrip()[:200] for line in plan.pseudocode if line.strip()][:20],
        symbols=symbols,
        shapes=prompt.check_shapes(plan.shapes, symbols),
        concepts=[concept for concept in plan.concepts if concept][:4],
        code=code,
        sources=sources,
        assumptions=checker.find_assumptions(code),
        mistakes=[CodeMistake(line=p.line, text=p.text) for p in state["problems"]],
        corrections=state["corrections"],
        equations=[
            RelatedEquation(section=e.section, page=e.page, position=e.position, number=e.number)
            for e in find_equations(job.blocks, sections)
        ],
        figures=[
            RelatedFigure(
                section=f.section, page=f.block.page, position=f.block.position, label=f.label
            )
            for f in figures
            if f.label and f.section in sections and f.part < 2
        ][:3],
    )


# --- The database


def _write(user_id: UUID, paper_id: UUID, part: str, replace: bool, write) -> CodePart:
    paper, _ = get_article(user_id, paper_id)
    before = _find_saved(user_id, paper_id, part)
    if before and not replace:
        return before
    with gateway.one_at_a_time(user_id, "code", BUSY):
        # Perhaps the same part was written while this request was waiting.
        saved = _find_saved(user_id, paper_id, part)
        if saved and (not before or saved.id != before.id):
            return saved
        gateway.check_allowed(user_id)
        check_indexed(paper)
        content, model = write(paper)
        return _save(user_id, paper_id, part, content, model)


def _get_roadmap(user_id: UUID, paper_id: UUID) -> tuple[CodePart, Roadmap]:
    saved = _find_saved(user_id, paper_id, "roadmap")
    if saved is None:
        raise AppError(409, "NO_ROADMAP", "The roadmap must be written first.")
    return saved, Roadmap.model_validate(saved.content)


def _find_saved(user_id: UUID, paper_id: UUID, part: str) -> CodePart | None:
    with owner_session(user_id) as db:
        return db.scalar(
            select(CodePart).where(
                CodePart.owner_id == user_id, CodePart.paper_id == paper_id, CodePart.part == part
            )
        )


def _save(
    user_id: UUID,
    paper_id: UUID,
    part: str,
    content: Roadmap | Guide | Validation | Repositories,
    model: str | None,
) -> CodePart:
    """The old one is only replaced now, when the new one is complete."""
    values = {
        "id": uuid4(),  # A new ID shows other requests that this is a new text.
        "content": content.model_dump(),
        "model": model,
        "version": prompt.VERSION,
        "created_at": func.clock_timestamp(),
    }
    try:
        with owner_session(user_id) as db:
            if part == "roadmap":
                db.execute(
                    delete(CodePart).where(
                        CodePart.owner_id == user_id,
                        CodePart.paper_id == paper_id,
                        CodePart.part.startswith("guide:"),
                    )
                )
            query = (
                insert(CodePart)
                .values(owner_id=user_id, paper_id=paper_id, part=part, **values)
                .on_conflict_do_update(constraint="uq_code_parts_part", set_=values)
                .returning(CodePart)
            )
            return db.scalars(query).one()
    except IntegrityError:  # The paper was deleted in the meantime.
        raise _paper_not_found() from None


def _nothing_written() -> AppError:
    return AppError(503, "NOTHING_WRITTEN", "The AI did not write a usable answer. Try again.")


def _paper_not_found() -> AppError:
    return AppError(404, "PAPER_NOT_FOUND", "This paper does not exist or was deleted.")
