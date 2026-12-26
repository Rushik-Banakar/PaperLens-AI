"""Make papers searchable. The worker does this when no paper is waiting to be read.

It also finds papers that were added before the search existed, or with an older version.
"""

import logging

from sqlalchemy import delete, select, text

from app.infrastructure.database import anonymous_session, owner_session
from app.papers.models import Block, Paper
from app.search import local_models
from app.search.models import StoredPassage
from app.search.passages import build_passages

VERSION = 1  # Increase this after changing passages or the embedding model.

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

    with owner_session(found.owner_id) as db:
        blocks = db.scalars(
            select(Block).where(Block.paper_id == found.paper_id).order_by(Block.position)
        ).all()
    passages = build_passages(list(blocks), local_models.count_tokens)
    vectors = local_models.embed_passages([f"{p.section}\n{p.text}" for p in passages])

    with owner_session(found.owner_id) as db:
        # The paper may have been deleted or read again in the meantime.
        paper = db.scalar(
            select(Paper)
            .where(
                Paper.id == found.paper_id,
                Paper.claim == found.claim,
                Paper.status.in_(("ready", "partial")),
            )
            .with_for_update()
        )
        if paper is None:
            return True
        db.execute(delete(StoredPassage).where(StoredPassage.paper_id == paper.id))
        db.add_all(
            StoredPassage(
                owner_id=paper.owner_id, paper_id=paper.id, embedding=vector, **vars(passage)
            )
            for passage, vector in zip(passages, vectors, strict=True)
        )
        paper.indexed_version, paper.index_attempts = VERSION, 0
    logger.info("Paper %s: %d passages are searchable", found.paper_id, len(passages))
    return True
