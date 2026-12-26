"""Rules for comparisons. A comparison is saved, and always belongs to the same 2 to 5 papers."""

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.accounts.service import get_level
from app.ai import gateway
from app.chat.prompt import READERS, check_marks
from app.comparisons import prompt
from app.comparisons.models import Comparison, ComparisonPaper, ComparisonQuestion
from app.comparisons.schemas import AnswerSource, ComparisonAnswer
from app.core.errors import AppError
from app.infrastructure.database import owner_session
from app.papers.models import Paper
from app.search.service import Hit, check_indexed, find
from app.summaries.models import Summary
from app.summaries.prompt import PARTS

TIMEOUT = 30
MAX_TOKENS = 2200
PATIENCE = 45  # Seconds to wait for the better model. A comparison is hard for the other one.
PASSAGE_CHARACTERS = 11_000  # Of all papers together. Each paper gets the same share.
PASSAGES_PER_PAPER = 5
EARLIER = 3  # Questions that a new question can refer to.
MAX_LISTED = 100
BUSY = "Another comparison is still being written."


@dataclass(frozen=True)
class Member:
    """One paper of a comparison, with what its summary says."""

    number: int
    title: str
    name: str
    paper: Paper | None  # None: it was deleted.
    items: dict[str, dict]  # Topic -> item of the summary.
    missing_parts: list[str]
    summarized_at: datetime | None


@dataclass(frozen=True)
class Report:
    comparison: Comparison
    members: list[Member]
    questions: list[ComparisonQuestion]

    @property
    def is_outdated(self) -> bool:
        written_at = self.comparison.written_at
        return self.comparison.version != prompt.VERSION or any(
            m.summarized_at and written_at and m.summarized_at > written_at for m in self.members
        )


def create(user_id: UUID, paper_ids: list[UUID]) -> Report:
    """Opens the saved comparison if these papers were already compared."""
    with gateway.one_at_a_time(user_id, "new_comparison", BUSY), owner_session(user_id) as db:
        papers = {
            paper.id: paper
            for paper in db.scalars(
                select(Paper).where(Paper.owner_id == user_id, Paper.id.in_(paper_ids))
            )
        }
        if len(papers) < len(paper_ids):
            raise _paper_not_found()
        if any(paper.status not in ("ready", "partial") for paper in papers.values()):
            raise AppError(409, "PAPER_NOT_READY", "One of these papers cannot be read yet.")
        comparison_id = _find_same(db, user_id, set(paper_ids))
        if comparison_id is None:
            comparison = Comparison(owner_id=user_id)
            db.add(comparison)
            db.flush()
            comparison_id = comparison.id
            db.add_all(
                ComparisonPaper(
                    comparison_id=comparison_id,
                    number=number,
                    owner_id=user_id,
                    paper_id=paper_id,
                    title=papers[paper_id].title,
                )
                for number, paper_id in enumerate(paper_ids, start=1)
            )
    return get(user_id, comparison_id)


def list_all(user_id: UUID) -> list[tuple[Comparison, list[ComparisonPaper]]]:
    with owner_session(user_id) as db:
        comparisons = db.scalars(
            select(Comparison)
            .where(Comparison.owner_id == user_id)
            .order_by(Comparison.created_at.desc(), Comparison.id)
            .limit(MAX_LISTED)
        ).all()
        papers = defaultdict(list)
        for row in db.scalars(
            select(ComparisonPaper)
            .where(ComparisonPaper.owner_id == user_id)
            .order_by(ComparisonPaper.number)
        ):
            papers[row.comparison_id].append(row)
    return [(comparison, papers[comparison.id]) for comparison in comparisons]


def get(user_id: UUID, comparison_id: UUID) -> Report:
    with owner_session(user_id) as db:
        comparison = db.scalar(
            select(Comparison).where(Comparison.owner_id == user_id, Comparison.id == comparison_id)
        )
        if comparison is None:
            raise _not_found()
        rows = db.execute(
            select(ComparisonPaper, Paper)
            .outerjoin(
                Paper,
                (Paper.id == ComparisonPaper.paper_id)
                & (Paper.owner_id == ComparisonPaper.owner_id),
            )
            .where(
                ComparisonPaper.owner_id == user_id,
                ComparisonPaper.comparison_id == comparison_id,
            )
            .order_by(ComparisonPaper.number)
        ).all()
        summaries = defaultdict(list)
        for summary in db.scalars(
            select(Summary).where(
                Summary.owner_id == user_id,
                Summary.paper_id.in_([paper.id for _, paper in rows if paper]),
                Summary.part.in_(PARTS),
            )
        ):
            summaries[summary.paper_id].append(summary)
        questions = db.scalars(
            select(ComparisonQuestion)
            .where(
                ComparisonQuestion.owner_id == user_id,
                ComparisonQuestion.comparison_id == comparison_id,
            )
            .order_by(ComparisonQuestion.created_at, ComparisonQuestion.id)
        ).all()
    names = short_names([row.title for row, _ in rows])
    members = [
        _to_member(row, name, paper, summaries[paper.id] if paper else [])
        for (row, paper), name in zip(rows, names, strict=True)
    ]
    return Report(comparison, members, list(questions))


def remove(user_id: UUID, comparison_id: UUID) -> None:
    with owner_session(user_id) as db:
        removed = db.execute(
            delete(Comparison).where(Comparison.owner_id == user_id, Comparison.id == comparison_id)
        )
    if not removed.rowcount:
        raise _not_found()


def write(user_id: UUID, comparison_id: UUID, replace: bool) -> Report:
    """Compares the summaries of the papers. All of them must have been written before."""
    before = get(user_id, comparison_id)
    if before.comparison.content and not replace:
        return before
    with gateway.one_at_a_time(user_id, "comparison", BUSY):
        # Perhaps it was written while this request was waiting.
        report = get(user_id, comparison_id)
        is_new = report.comparison.written_at != before.comparison.written_at
        if report.comparison.content and (not replace or is_new):
            return report
        if any(member.paper is None for member in report.members):
            raise AppError(
                409,
                "PAPER_DELETED",
                "One of these papers was deleted. Start a new comparison with the others.",
            )
        if any(member.missing_parts for member in report.members):
            raise AppError(409, "SUMMARY_MISSING", "The papers must be summarized first.")
        facts = prompt.to_facts([member.items for member in report.members])
        answer, model = gateway.ask(
            user_id,
            "comparison",
            prompt.COMPARE.format(reader=READERS[get_level(user_id)]),
            prompt.compare_content([member.title for member in report.members], facts),
            prompt.CompareAnswer,
            timeout=TIMEOUT,
            max_tokens=MAX_TOKENS,
            patience=PATIENCE,
        )
        content = prompt.check(answer, facts, [member.name for member in report.members])
        if not content.similarities and not content.differences:
            raise AppError(
                503, "NOTHING_WRITTEN", "The AI did not write a usable comparison. Try again."
            )
        with owner_session(user_id) as db:
            db.execute(
                update(Comparison)
                .where(Comparison.owner_id == user_id, Comparison.id == comparison_id)
                .values(
                    content=content.model_dump(),
                    model=model,
                    version=prompt.VERSION,
                    written_at=func.clock_timestamp(),
                )
            )
    return get(user_id, comparison_id)


def ask(user_id: UUID, comparison_id: UUID, question: str) -> ComparisonQuestion:
    with gateway.one_at_a_time(user_id, "comparison", BUSY):
        report = get(user_id, comparison_id)
        members = [member for member in report.members if member.paper]
        if not members:
            raise AppError(409, "PAPER_DELETED", "All papers of this comparison were deleted.")
        gateway.check_allowed(user_id)
        for member in members:
            check_indexed(member.paper)
        passages = _find_passages(user_id, members, question)
        earlier = [
            {"question": old.question, "answer": check_marks(old.answer["text"], 0)[0]}
            for old in report.questions[-EARLIER:]
        ]
        content = [(member.name, hit.section, hit.text) for member, hit in passages]
        answer, model = gateway.ask(
            user_id,
            "comparison",
            prompt.ANSWER.format(reader=READERS[get_level(user_id)]),
            prompt.answer_content(question, earlier, content),
            prompt.QuestionAnswer,
            timeout=TIMEOUT,
        )
        row = ComparisonQuestion(
            owner_id=user_id,
            comparison_id=comparison_id,
            question=question,
            answer=_check_answer(answer, members, passages).model_dump(),
            model=model,
        )
        try:
            with owner_session(user_id) as db:
                db.add(row)
                db.flush()
                db.refresh(row)
                db.expunge(row)
        except IntegrityError:  # The comparison was deleted in the meantime.
            raise _not_found() from None
        return row


# --- Details of the papers


def short_names(titles: list[str]) -> list[str]:
    """ "BERT: Pre-training of ..." is "BERT". Without a colon, the start of the title."""
    names: list[str] = []
    for title in titles:
        name = title.split(": ")[0].strip()
        if not 2 <= len(name) <= 45:
            name = title if len(title) <= 45 else title[:42].rsplit(" ", 1)[0] + "…"
        while name in names:
            name += "*"
        names.append(name)
    return names


def published(arxiv_id: str | None) -> str | None:
    """Year and month of the first version. They are part of every arXiv ID."""
    match = re.search(r"(?:^|/)(\d\d)(0[1-9]|1[0-2])", arxiv_id or "")
    if not match:
        return None
    return f"{19 if int(match[1]) > 90 else 20}{match[1]}-{match[2]}"


def _to_member(
    row: ComparisonPaper, name: str, paper: Paper | None, summaries: list[Summary]
) -> Member:
    written = {summary.part for summary in summaries}
    return Member(
        number=row.number,
        title=row.title,
        name=name,
        paper=paper,
        items={item["topic"]: item for summary in summaries for item in summary.items},
        missing_parts=[part for part in PARTS if part not in written] if paper else [],
        summarized_at=max((summary.created_at for summary in summaries), default=None),
    )


def _find_same(db: Session, user_id: UUID, paper_ids: set[UUID]) -> UUID | None:
    sets = defaultdict(set)
    for comparison_id, paper_id in db.execute(
        select(ComparisonPaper.comparison_id, ComparisonPaper.paper_id).where(
            ComparisonPaper.owner_id == user_id
        )
    ):
        sets[comparison_id].add(paper_id)
    return next((key for key, ids in sets.items() if ids == paper_ids), None)


# --- Questions


def _find_passages(user_id: UUID, members: list[Member], question: str) -> list[tuple[Member, Hit]]:
    """Every paper is searched alone and gets the same space, so a long one cannot push out the
    others (ADR-010)."""
    share = PASSAGE_CHARACTERS // len(members)
    passages = []
    for member in members:
        size = 0
        for hit in find(user_id, [member.paper.id], question, PASSAGES_PER_PAPER):
            if size and size + len(hit.text) > share:
                break
            passages.append((member, hit))
            size += len(hit.text)
    return passages


def _check_answer(
    answer: prompt.QuestionAnswer, members: list[Member], passages: list[tuple[Member, Hit]]
) -> ComparisonAnswer:
    text, numbers = check_marks(answer.answer.strip(), len(passages))
    if not text:
        raise AppError(503, "NOTHING_WRITTEN", "The AI did not write an answer. Try again.")
    sources = []
    for number in numbers:
        member, hit = passages[number - 1]
        sources.append(
            AnswerSource(
                number=number,
                paper=member.number,
                section=hit.section,
                page=hit.page,
                position=hit.position,
                quote=hit.text[:200],
            )
        )
    cited = {source.paper for source in sources}
    return ComparisonAnswer(
        text=text,
        was_found=answer.found,
        sources=sources,
        not_cited=[member.number for member in members if member.number not in cited],
    )


def _not_found() -> AppError:
    return AppError(404, "COMPARISON_NOT_FOUND", "This comparison does not exist or was deleted.")


def _paper_not_found() -> AppError:
    return AppError(404, "PAPER_NOT_FOUND", "One of these papers does not exist or was deleted.")
