"""Rules for summaries. Each part is written once, when the user asks for it, and saved."""

import re
from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from app.accounts.service import get_level
from app.ai import gateway
from app.chat.prompt import READERS
from app.concepts.terms import without_references
from app.core.errors import AppError
from app.infrastructure.database import owner_session
from app.papers.models import Block, Paper
from app.papers.service import get_article
from app.search.models import StoredPassage
from app.search.service import Hit, check_indexed, find
from app.summaries import prompt
from app.summaries.models import Summary

MAX_CHARACTERS = 10_000  # Of all passages in one request: about 2,500 tokens.
TIMEOUT = 25
SECTION_TOPIC = prompt.Topic("summary", "what this section says, with its most important facts", "")
NUMBERED = re.compile(r"(?:\d+|[IVX]+|[A-Z])\.?\s+\S")  # "3 Method", but not "3.2 Method".
NAMED = re.compile(
    r"(?:abstract|introduction|discussion|conclusions?|limitations|appendix)\b", re.IGNORECASE
)


@dataclass(frozen=True)
class Section:
    part: str
    title: str
    page: int
    position: int
    end: int  # The position of the next section.


def get_summary(user_id: UUID, paper_id: UUID) -> tuple[list[Summary], list[Section]]:
    _, rows = get_article(user_id, paper_id)
    with owner_session(user_id) as db:
        summaries = db.scalars(
            select(Summary).where(Summary.owner_id == user_id, Summary.paper_id == paper_id)
        ).all()
    return list(summaries), find_sections([row[0] for row in rows])


def summarize(user_id: UUID, paper_id: UUID, part: str, replace: bool) -> Summary:
    paper, rows = get_article(user_id, paper_id)
    before = _find_saved(user_id, paper_id, part)
    if before and not replace:
        return before
    sections = find_sections([row[0] for row in rows])
    section = next((s for s in sections if s.part == part), None)
    if part not in prompt.PARTS and section is None:
        raise AppError(404, "SECTION_NOT_FOUND", "This section does not exist. Reload the page.")

    with gateway.one_at_a_time(user_id, "summarize", "Another summary is still being written."):
        # Perhaps the same part was written while this request was waiting.
        saved = _find_saved(user_id, paper_id, part)
        if saved and (not replace or saved.created_at != before.created_at):
            return saved
        gateway.check_allowed(user_id)
        check_indexed(paper)
        if section:
            topics, length = [SECTION_TOPIC], "2 to 5 sentences"
            passages, coverage = _read_section(user_id, paper, section)
        else:
            topics, length = prompt.PARTS[part], "1 to 3 sentences"
            passages, coverage = _find_passages(user_id, paper, topics), 100
        answer, model = gateway.ask(
            user_id,
            "summary",
            prompt.instructions(topics, READERS[get_level(user_id)], length),
            prompt.content(paper.title, passages),
            prompt.Answer,
            timeout=TIMEOUT,
        )
        items = [_check(topic.name, answer.root.get(topic.name), passages) for topic in topics]
        if not any(item["text"] for item in items):
            raise AppError(
                503, "NOTHING_WRITTEN", "The AI did not find enough to write about. Try again."
            )
        return _save(user_id, paper_id, part, items, coverage, model)


def find_sections(blocks: list[Block]) -> list[Section]:
    """The main sections. Subsections belong to the main section before them."""
    blocks = without_references(blocks)
    if not blocks:
        return []
    headings = [block for block in blocks if block.kind == "heading"]
    main = [h for h in headings if NUMBERED.match(h.text) or NAMED.match(h.text)]
    if len(main) < 3:  # This paper does not number its sections.
        top = min((heading.level or 1 for heading in headings), default=1)
        main = [heading for heading in headings if (heading.level or 1) == top]
    ends = [heading.position for heading in main[1:]] + [blocks[-1].position + 1]
    with_text = {block.position for block in blocks if block.kind == "paragraph"}
    return [
        Section(f"section-{h.position}", h.text[:200], h.page, h.position, end)
        for h, end in zip(main, ends, strict=True)
        if any(h.position < position < end for position in with_text)
    ]


def _find_passages(user_id: UUID, paper: Paper, topics: list[prompt.Topic]) -> list[Hit]:
    """The start of the paper, and the best passages for each topic in turn."""
    start = _load_passages(user_id, paper.id)[:2]
    found = [find(user_id, [paper.id], topic.query, 4) for topic in topics]
    in_turn = [hits[rank] for rank in range(4) for hits in found if rank < len(hits)]
    chosen: dict[UUID, Hit] = {}
    size = 0
    for hit in start + in_turn:
        if hit.id not in chosen and size + len(hit.text) <= MAX_CHARACTERS:
            chosen[hit.id] = hit
            size += len(hit.text)
    return sorted(chosen.values(), key=lambda hit: hit.position)


def _read_section(user_id: UUID, paper: Paper, section: Section) -> tuple[list[Hit], int]:
    """All passages of a section. From a very long one, some are left out evenly."""
    passages = [
        passage
        for passage in _load_passages(user_id, paper.id)
        if section.position < passage.position < section.end
    ]
    total = sum(len(passage.text) for passage in passages)
    kept, taken, seen = [], 0, 0
    for passage in passages:
        seen += len(passage.text)
        # Keep a passage when we are behind an even share of the section so far.
        fair_share = seen * min(1, MAX_CHARACTERS / max(total, 1))
        if taken + len(passage.text) <= fair_share or not kept:
            kept.append(passage)
            taken += len(passage.text)
    return kept, round(100 * taken / max(total, 1))


def _load_passages(user_id: UUID, paper_id: UUID) -> list[Hit]:
    columns = [getattr(StoredPassage, name) for name in Hit.__dataclass_fields__ if name != "score"]
    with owner_session(user_id) as db:
        rows = db.execute(
            select(*columns)
            .where(StoredPassage.owner_id == user_id, StoredPassage.paper_id == paper_id)
            .order_by(StoredPassage.position, StoredPassage.id)
        ).all()
    return [Hit(**row._mapping) for row in rows]


def _check(topic: str, item: prompt.Item | None, passages: list[Hit]) -> dict:
    """Keep a text only if it names passages that we sent, and has no invented numbers."""
    numbers = sorted({n for n in item.sources if 1 <= n <= len(passages)}) if item else []
    text = prompt.without_invented_numbers(item.text, passages) if numbers else ""
    if not text:
        return {"topic": topic, "text": "", "sources": []}
    sources: dict[str, dict] = {}
    for hit in (passages[number - 1] for number in numbers):
        source = {"section": hit.section, "page": hit.page, "position": hit.position}
        sources.setdefault(hit.section, source)
    return {"topic": topic, "text": text, "sources": list(sources.values())}


def _find_saved(user_id: UUID, paper_id: UUID, part: str) -> Summary | None:
    with owner_session(user_id) as db:
        return db.scalar(
            select(Summary).where(
                Summary.owner_id == user_id, Summary.paper_id == paper_id, Summary.part == part
            )
        )


def _save(
    user_id: UUID, paper_id: UUID, part: str, items: list[dict], coverage: int, model: str
) -> Summary:
    """The old text is only replaced now, when the new one is complete."""
    values = {
        "items": items,
        "coverage": coverage,
        "model": model,
        "version": prompt.VERSION,
        "created_at": func.clock_timestamp(),
    }
    try:
        with owner_session(user_id) as db:
            query = (
                insert(Summary)
                .values(id=uuid4(), owner_id=user_id, paper_id=paper_id, part=part, **values)
                .on_conflict_do_update(constraint="uq_summaries_part", set_=values)
                .returning(Summary)
            )
            return db.scalars(query).one()
    except IntegrityError:  # The paper was deleted in the meantime.
        raise AppError(
            404, "PAPER_NOT_FOUND", "This paper does not exist or was deleted."
        ) from None
