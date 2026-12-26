"""Find the passages that answer a question (hybrid search, see ADR-016)."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import Text, cast, func, select
from sqlalchemy.dialects.postgresql import TSQUERY

from app.core.errors import AppError
from app.infrastructure.database import owner_session
from app.papers.models import Paper
from app.search import local_models
from app.search.indexer import VERSION
from app.search.models import StoredPassage

CANDIDATES = 20  # From each kind of search.
RATED = 12
RATING_SECONDS = 4
RANK_CONSTANT = 60  # The usual value for reciprocal rank fusion.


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
    return hits[:limit]


def find(user_id: UUID, paper_ids: list[UUID], question: str, limit: int) -> list[Hit]:
    """Search by meaning and by words, and prefer passages that are high in both lists."""
    vector = local_models.embed_question(question)
    # Any of the words may match. Asking for all of them finds nothing for real questions.
    all_words = cast(func.plainto_tsquery("english", question), Text)
    any_word = cast(func.replace(func.replace(all_words, "&", "|"), "<->", "|"), TSQUERY)
    in_scope = (StoredPassage.owner_id == user_id, StoredPassage.paper_id.in_(paper_ids))
    columns = [getattr(StoredPassage, name) for name in Hit.__dataclass_fields__ if name != "score"]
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
