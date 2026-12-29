"""Make papers searchable. The worker does this when no paper is waiting to be read.

It also finds papers that were added before the search existed, or with an older version.
"""

import logging
from uuid import UUID

from sqlalchemy import delete, func, select, text

from app.infrastructure.database import anonymous_session, owner_session
from app.papers.models import Block, Paper
from app.search import local_models
from app.search.models import StoredPassage
from app.search.passages import build_passages

VERSION = 2  # Increase this after changing passages or the embedding model.

logger = logging.getLogger("worker")


def index_next() -> bool:
    """Make one paper searchable. Returns False when there is nothing to do."""
    with anonymous_session() as db:
        found = db.execute(
            text("SELECT paper_id, owner_id, claim FROM next_paper_to_index(:version)"),
            {"version": VERSION},
        ).one_or_none()
    if found is None:
        return False
    _index(found.owner_id, found.paper_id, found.claim)
    return True


def index_paper(paper: Paper) -> bool:
    """Make this paper searchable now. The online version has no worker that does it later.

    Returns False if another request is already doing it.
    """
    with owner_session(paper.owner_id) as db:
        # The database gives the lock back when this block ends, even after a crash.
        lock = func.pg_try_advisory_xact_lock(func.hashtextextended(f"index:{paper.id}", 0))
        if not db.scalar(select(lock)):
            return False
        version = db.scalar(select(Paper.indexed_version).where(Paper.id == paper.id))
        if version != VERSION:
            _index(paper.owner_id, paper.id, paper.claim)
    return True


def _index(owner_id: UUID, paper_id: UUID, claim: int) -> None:
    with owner_session(owner_id) as db:
        blocks = db.scalars(
            select(Block).where(Block.paper_id == paper_id).order_by(Block.position)
        ).all()
    passages = build_passages(list(blocks), local_models.count_tokens)
    vectors = local_models.embed_passages([f"{p.section}\n{p.text}" for p in passages])

    with owner_session(owner_id) as db:
        # The paper may have been deleted or read again in the meantime.
        paper = db.scalar(
            select(Paper)
            .where(
                Paper.id == paper_id,
                Paper.claim == claim,
                Paper.status.in_(("ready", "partial")),
            )
            .with_for_update()
        )
        if paper is None:
            return
        db.execute(delete(StoredPassage).where(StoredPassage.paper_id == paper.id))
        db.add_all(
            StoredPassage(
                owner_id=paper.owner_id, paper_id=paper.id, embedding=vector, **vars(passage)
            )
            for passage, vector in zip(passages, vectors, strict=True)
        )
        paper.indexed_version, paper.index_attempts = VERSION, 0
    logger.info("Paper %s: %d passages are searchable", paper_id, len(passages))
