"""Library rules: add, list, cancel, retry and delete papers."""

import hashlib
import unicodedata
from uuid import UUID, uuid4

from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.infrastructure.database import owner_session
from app.papers import arxiv, problems
from app.papers.models import Paper, PaperFile

MAX_BYTES = 25 * 1024 * 1024
MAX_PAPERS = 200  # Per user. Protects the disk.


def add_upload(user_id: UUID, pdf: bytes, file_name: str) -> tuple[Paper, bool]:
    file_name = _clean_name(file_name) or "paper.pdf"
    title = file_name.removesuffix(".pdf").replace("_", " ") or file_name
    return _add(user_id, pdf, file_name=file_name, title=title)


def import_from_arxiv(user_id: UUID, link_or_id: str) -> tuple[Paper, bool]:
    arxiv_id = arxiv.read_arxiv_id(link_or_id)
    # The same link again: answer without downloading it again.
    with owner_session(user_id) as db:
        existing = db.scalar(
            select(Paper).where(Paper.owner_id == user_id, Paper.arxiv_id == arxiv_id).limit(1)
        )
    if existing:
        return existing, True

    download = arxiv.download(arxiv_id)
    return _add(
        user_id,
        download.pdf,
        file_name=f"{arxiv_id.replace('/', '_')}.pdf",
        title=download.title or f"arXiv:{arxiv_id}",
        authors=download.authors,
        arxiv_id=arxiv_id,
    )


def list_papers(
    user_id: UUID, search: str, status: str | None, limit: int, offset: int
) -> tuple[list[Paper], int]:
    conditions = [Paper.owner_id == user_id]
    if search:
        # autoescape: a "%" typed by the user is just a character, not a wildcard.
        conditions.append(
            or_(
                Paper.title.icontains(search, autoescape=True),
                func.array_to_string(Paper.authors, " ").icontains(search, autoescape=True),
                Paper.arxiv_id.icontains(search, autoescape=True),
            )
        )
    if status:
        conditions.append(Paper.status == status)
    with owner_session(user_id) as db:
        total = db.scalar(select(func.count()).select_from(Paper).where(*conditions))
        papers = db.scalars(
            select(Paper)
            .where(*conditions)
            .order_by(Paper.created_at.desc(), Paper.id)
            .limit(limit)
            .offset(offset)
        ).all()
    return list(papers), total


def get_paper(user_id: UUID, paper_id: UUID) -> Paper:
    with owner_session(user_id) as db:
        return _find(db, user_id, paper_id)


def get_pdf(user_id: UUID, paper_id: UUID) -> bytes:
    with owner_session(user_id) as db:
        content = db.scalar(
            select(PaperFile.content).where(
                PaperFile.owner_id == user_id, PaperFile.paper_id == paper_id
            )
        )
    if content is None:
        raise _not_found()
    return content


def cancel(user_id: UUID, paper_id: UUID) -> Paper:
    with owner_session(user_id) as db:
        paper = _find(db, user_id, paper_id, lock=True)
        if paper.status not in ("queued", "processing"):
            raise AppError(409, "NOT_PROCESSING", "This paper is no longer being processed.")
        paper.status, paper.stage, paper.claimed_until = "canceled", None, None
        return paper


def retry(user_id: UUID, paper_id: UUID) -> Paper:
    with owner_session(user_id) as db:
        paper = _find(db, user_id, paper_id, lock=True)
        if not problems.can_retry(paper.status, paper.problem):
            raise AppError(409, "CANNOT_RETRY", "This paper cannot be processed again.")
        paper.status, paper.problem, paper.attempts = "queued", None, 0
        return paper


def delete_paper(user_id: UUID, paper_id: UUID) -> None:
    """The database deletes the file, text and pictures together with the paper."""
    with owner_session(user_id) as db:
        _find(db, user_id, paper_id)
        db.execute(delete(Paper).where(Paper.owner_id == user_id, Paper.id == paper_id))


def _add(user_id: UUID, pdf: bytes, **details) -> tuple[Paper, bool]:
    if not pdf.startswith(b"%PDF-"):
        raise AppError(415, "NOT_A_PDF", problems.MESSAGES["NOT_A_PDF"])
    content_hash = hashlib.sha256(pdf).digest()
    with owner_session(user_id) as db:
        count = db.scalar(select(func.count()).select_from(Paper).where(Paper.owner_id == user_id))
        # Two identical uploads at the same moment still create only one paper.
        new_id = db.scalar(
            insert(Paper)
            .values(
                id=uuid4(),
                owner_id=user_id,
                content_hash=content_hash,
                byte_count=len(pdf),
                **details,
            )
            .on_conflict_do_nothing(constraint="uq_papers_content")
            .returning(Paper.id)
        )
        if new_id is None:
            existing = select(Paper).where(
                Paper.owner_id == user_id, Paper.content_hash == content_hash
            )
            return db.scalars(existing).one(), True
        if count >= MAX_PAPERS:
            raise AppError(
                409,
                "LIBRARY_FULL",
                f"Your library is full ({MAX_PAPERS} papers). Delete one first.",
            )
        db.add(PaperFile(paper_id=new_id, owner_id=user_id, content=pdf))
        db.flush()
        return db.get_one(Paper, new_id), False


def _find(db: Session, user_id: UUID, paper_id: UUID, lock: bool = False) -> Paper:
    query = select(Paper).where(Paper.owner_id == user_id, Paper.id == paper_id)
    paper = db.scalar(query.with_for_update() if lock else query)
    if paper is None:  # Also when it belongs to someone else: do not reveal that it exists.
        raise _not_found()
    return paper


def _clean_name(name: str) -> str:
    name = name.replace("\\", "/").rsplit("/", 1)[-1]
    return "".join(c for c in name if unicodedata.category(c)[0] != "C").strip()[:200]


def _not_found() -> AppError:
    return AppError(404, "PAPER_NOT_FOUND", "This paper does not exist or was deleted.")
