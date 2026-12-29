"""Find the passages that answer a question (hybrid search, see ADR-016)."""

import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from uuid import UUID

from sqlalchemy import Text, cast, func, select
from sqlalchemy.dialects.postgresql import TSQUERY

from app.core.config import get_demo_settings
from app.core.errors import AppError
from app.infrastructure.database import owner_session
from app.papers.models import Paper
from app.search import indexer, local_models, overview
from app.search.indexer import VERSION
from app.search.models import StoredPassage

CANDIDATES = 20  # From each kind of search.
RATED = 20  # Tables with results are often far down in both kinds of search.
RATING_SECONDS = 4
RANK_CONSTANT = 60  # The usual value for reciprocal rank fusion.
TABLES = 2  # Places for tables that the best passages mention.
TABLE_MENTION = re.compile(r"\btable\s+(\d+)", re.I)


@dataclass(frozen=True)
class Hit:
    id: UUID
    paper_id: UUID
    position: int
    last_position: int
    page: int
    section: str
    text: str
    score: float | None = None  # From the ranking model: above 0 usually answers the question.


def check_indexed(paper: Paper) -> None:
    if paper.indexed_version == VERSION:
        return
    # Online, there is no worker that would do it.
    if get_demo_settings().demo_mode and indexer.index_paper(paper):
        paper.indexed_version = VERSION
        return
    if paper.index_attempts >= 3:
        raise AppError(
            409, "INDEX_FAILED", "This paper could not be prepared for questions and summaries."
        )
    raise AppError(
        409, "NOT_INDEXED", "This paper is still being prepared for AI. Try again in a minute."
    )


def search(user_id: UUID, paper_ids: list[UUID], question: str, limit: int) -> list[Hit]:
    """The best passages, best first, rated by the ranking model if there is time for it."""
    hits = find(user_id, paper_ids, question, RATED)
    scores = local_models.rate(question, [f"{h.section}\n{h.text}" for h in hits], RATING_SECONDS)
    if scores is not None:
        rated = [Hit(**(vars(h) | {"score": s})) for h, s in zip(hits, scores, strict=True)]
        hits = sorted(rated, key=lambda hit: -hit.score)
    return add_tables(user_id, question, hits, limit)


def search_paper(user_id: UUID, paper_id: UUID, question: str, limit: int) -> list[Hit]:
    """Like "search", but a question about the whole paper gets its abstract and conclusion."""
    start = []
    if overview.is_broad(question):
        start = overview.pick(load_passages(user_id, paper_id))
    known = {hit.id for hit in start}
    hits = search(user_id, [paper_id], question, limit - len(start))
    return start + [hit for hit in hits if hit.id not in known]


def add_tables(user_id: UUID, question: str, hits: list[Hit], limit: int) -> list[Hit]:
    """The best hits. The last ones make room for the tables that the first three talk about.

    A text says "Table 2 shows our results", but the numbers are only in the table. Both kinds of
    search and the ranking model rate a table low, because it has almost no words.
    """
    numbers = {n for hit in hits[:3] for n in TABLE_MENTION.findall(hit.text)}
    if not numbers:
        return hits[:limit]
    any_word = _any_word(question)
    with owner_session(user_id) as db:
        rows = db.execute(
            select(*_columns())
            .where(
                StoredPassage.owner_id == user_id,
                StoredPassage.paper_id.in_({hit.paper_id for hit in hits[:3]}),
                StoredPassage.text.op("~*")(rf"^table\s+({'|'.join(sorted(numbers))})\s*[:.]"),
            )
            .order_by(func.ts_rank_cd(StoredPassage.words, any_word).desc(), StoredPassage.id)
            .limit(TABLES)
        ).all()
    kept = {hit.id for hit in hits[: limit - TABLES]}
    tables = [Hit(**row._mapping) for row in rows if row.id not in kept]
    added = {table.id for table in tables}
    best = [hit for hit in hits if hit.id not in added][: limit - len(tables)]
    return best + [replace(table, score=best[-1].score) for table in tables]


def find(user_id: UUID, paper_ids: list[UUID], question: str, limit: int) -> list[Hit]:
    """Search by meaning and by words, and prefer passages that are high in both lists."""
    vector = local_models.embed_question(question)
    any_word = _any_word(question)
    in_scope = (StoredPassage.owner_id == user_id, StoredPassage.paper_id.in_(paper_ids))
    columns = _columns()
    with owner_session(user_id) as db:
        by_meaning = db.execute(
            select(*columns)
            .where(*in_scope)
            .order_by(StoredPassage.embedding.cosine_distance(vector), StoredPassage.id)
            .limit(CANDIDATES)
        ).all()
        by_words = db.execute(
            select(*columns)
            .where(*in_scope, StoredPassage.words.op("@@")(any_word))
            .order_by(func.ts_rank_cd(StoredPassage.words, any_word).desc(), StoredPassage.id)
            .limit(CANDIDATES)
        ).all()

    points: dict[UUID, float] = {}
    hits: dict[UUID, Hit] = {}
    for rows in (by_meaning, by_words):
        for rank, row in enumerate(rows, start=1):
            hits[row.id] = Hit(**row._mapping)
            points[row.id] = points.get(row.id, 0) + 1 / (RANK_CONSTANT + rank)
    best = sorted(hits.values(), key=lambda hit: (-points[hit.id], str(hit.id)))
    return best[:limit]


def _any_word(question: str):
    """Any of the words may match. Asking for all of them finds nothing for real questions."""
    all_words = cast(func.plainto_tsquery("english", question), Text)
    return cast(func.replace(func.replace(all_words, "&", "|"), "<->", "|"), TSQUERY)


def _columns() -> list:
    return [getattr(StoredPassage, name) for name in Hit.__dataclass_fields__ if name != "score"]


def find_for_topics(
    user_id: UUID, paper_id: UUID, queries: Iterable[str], max_characters: int
) -> list[Hit]:
    """The start of a paper, and the best passages for each query in turn, in reading order."""
    start = load_passages(user_id, paper_id)[:2]
    found = [find(user_id, [paper_id], query, 4) for query in queries]
    in_turn = [hits[rank] for rank in range(4) for hits in found if rank < len(hits)]
    chosen: dict[UUID, Hit] = {}
    size = 0
    for hit in start + in_turn:
        if hit.id not in chosen and size + len(hit.text) <= max_characters:
            chosen[hit.id] = hit
            size += len(hit.text)
    return sorted(chosen.values(), key=lambda hit: hit.position)


def load_passages(user_id: UUID, paper_id: UUID) -> list[Hit]:
    """All passages of a paper in reading order."""
    with owner_session(user_id) as db:
        rows = db.execute(
            select(*_columns())
            .where(StoredPassage.owner_id == user_id, StoredPassage.paper_id == paper_id)
            .order_by(StoredPassage.position, StoredPassage.id)
        ).all()
    return [Hit(**row._mapping) for row in rows]
