"""Processes waiting papers, one at a time. Started with: python -m app.papers.worker

When nothing is waiting, it makes papers searchable for questions and summaries.

A worker "claims" a paper for a short time and keeps extending the claim while it works.
If the worker crashes, the claim runs out and the paper is picked up again.
"""

import logging
import re
import signal
import sys
import threading
from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.concepts.models import Explanation
from app.equations.models import EquationPart
from app.figures.models import FigureAnalysis, FigureQuestion
from app.infrastructure.database import anonymous_session, owner_session
from app.papers import problems
from app.papers.models import Block, BlockPicture, Paper, PaperFile
from app.papers.parser_client import (
    ParserClient,
    ParserFailed,
    PdfRejected,
    ReadResult,
    Stopped,
)
from app.search import indexer, local_models
from app.search.models import StoredPassage
from app.summaries.models import Summary

CLAIM_SECONDS = 60
MAX_ATTEMPTS = 3
IDLE_SECONDS = 2
SECTION_NAME = re.compile(r"\d|abstract|introduction|contents", re.IGNORECASE)

logger = logging.getLogger("worker")


@dataclass(frozen=True)
class Claim:
    paper_id: UUID
    owner_id: UUID
    number: int
    attempts: int


def process_next(parser: ParserClient) -> bool:
    """Process one paper. Returns False when nothing is waiting."""
    claim = _claim_next()
    if claim is None:
        return False
    logger.info("Paper %s: started, attempt %d", claim.paper_id, claim.attempts)
    try:
        status = _process(claim, parser)
        logger.info("Paper %s: %s", claim.paper_id, status)
    except Stopped:
        logger.info("Paper %s: stopped, no longer needed", claim.paper_id)
    return True


def _process(claim: Claim, parser: ParserClient) -> str:
    if claim.attempts > MAX_ATTEMPTS:  # It crashed the worker again and again.
        return _finish(claim, "failed", "PARSER_FAILED")
    with owner_session(claim.owner_id) as db:
        pdf = db.scalar(select(PaperFile.content).where(PaperFile.paper_id == claim.paper_id))
    if pdf is None:  # Deleted a moment ago.
        raise Stopped

    def keep_going() -> bool:
        return _extend(claim)

    try:
        checked = parser.check(pdf, keep_going)
        _update(claim, stage="reading", page_count=checked.page_count)
        result = parser.read(pdf, keep_going)
        _update(claim, stage="saving")
        return _publish(claim, result)
    except PdfRejected as rejection:
        known = rejection.code in problems.MESSAGES
        return _finish(claim, "failed", rejection.code if known else "PARSER_FAILED")
    except ParserFailed as error:
        logger.warning("Paper %s: parser failed: %s", claim.paper_id, error)
        return _finish(claim, "failed", "PARSER_FAILED")


def _claim_next() -> Claim | None:
    with anonymous_session() as db:
        row = db.execute(
            text("SELECT paper_id, owner_id, claim, attempts FROM claim_next_paper(:seconds)"),
            {"seconds": CLAIM_SECONDS},
        ).one_or_none()
    return Claim(*row) if row else None


def _still_mine(claim: Claim):
    """False after the user cancels or deletes the paper, or another worker takes it."""
    return (
        (Paper.id == claim.paper_id)
        & (Paper.claim == claim.number)
        & (Paper.status == "processing")
    )


def _extend(claim: Claim) -> bool:
    until = func.now() + func.make_interval(0, 0, 0, 0, 0, 0, CLAIM_SECONDS)
    with owner_session(claim.owner_id) as db:
        result = db.execute(update(Paper).where(_still_mine(claim)).values(claimed_until=until))
    return result.rowcount == 1


def _update(claim: Claim, **values) -> None:
    with owner_session(claim.owner_id) as db:
        if db.execute(update(Paper).where(_still_mine(claim)).values(**values)).rowcount != 1:
            raise Stopped


def _finish(claim: Claim, status: str, problem: str | None) -> str:
    _update(claim, status=status, problem=problem, stage=None, claimed_until=None)
    return status


def _publish(claim: Claim, result: ReadResult) -> str:
    """Save everything in one transaction: readers see the whole article or nothing."""
    with owner_session(claim.owner_id) as db:
        # The lock makes "cancel" and "delete" wait, or makes us notice them here.
        paper = db.scalar(select(Paper).where(_still_mine(claim)).with_for_update())
        if paper is None:
            raise Stopped
        db.execute(delete(Block).where(Block.paper_id == paper.id))
        # They belong to the old text.
        for table in (
            Explanation,
            StoredPassage,
            Summary,
            EquationPart,
            FigureAnalysis,
            FigureQuestion,
        ):
            db.execute(delete(table).where(table.paper_id == paper.id))
        paper.indexed_version, paper.index_attempts = None, 0
        _add_blocks(db, paper, result)
        if paper.arxiv_id is None:  # arXiv already told us the right title.
            paper.title = _find_title(result) or paper.title
        complete = result.method == "structured"
        paper.status = "ready" if complete else "partial"
        paper.problem = None if complete else "BASIC_LAYOUT"
        paper.stage = paper.claimed_until = None
        return paper.status


def _find_title(result: ReadResult) -> str | None:
    """The title block, or else a heading on page 1 that is not a section name."""
    for block in result.blocks:
        if block.page > 1 or SECTION_NAME.match(block.text):
            return None
        if block.kind in ("title", "heading"):
            return block.text[:500]
    return None


def _add_blocks(db: Session, paper: Paper, result: ReadResult) -> None:
    pictures = []
    for position, parsed in enumerate(result.blocks):
        block_id = uuid4()
        fields = parsed.model_dump(exclude={"picture"})
        db.add(
            Block(
                id=block_id,
                owner_id=paper.owner_id,
                paper_id=paper.id,
                position=position,
                **fields,
            )
        )
        if picture := parsed.picture:
            pictures.append(
                BlockPicture(
                    block_id=block_id,
                    owner_id=paper.owner_id,
                    png=picture.png,
                    width=picture.width,
                    height=picture.height,
                )
            )
    db.flush()  # The blocks must exist before their pictures.
    db.add_all(pictures)


def _index_next() -> bool:
    try:
        found = indexer.index_next()
    except SQLAlchemyError:
        raise
    except Exception:  # A problem in the search models must never stop papers from being read.
        logger.exception("A paper could not be made searchable")
        return True
    if not found:
        local_models.unload()  # Gives the memory back. It loads again in a second.
    return found


def run() -> None:
    stop = threading.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stop.set())
    parser = ParserClient()
    logger.info("Ready")
    while not stop.is_set():
        try:
            found = process_next(parser) or _index_next()
        except SQLAlchemyError as error:
            # For example a database restart. The claim runs out and the paper is retried.
            logger.warning("Database problem: %s", type(error).__name__)
            found = False
        if not found:
            stop.wait(IDLE_SECONDS)


if __name__ == "__main__":
    logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(message)s")
    run()
