"""Adds a paper from arXiv in the online version, which has no room for our PDF reader.

It reads arXiv's web version of the paper, see web_version.py. This takes seconds, not minutes, so
it happens while the user waits. The website then asks to make the paper searchable, which takes
longer. A web page has no page numbers: the page of its blocks is 0.
"""

import hashlib
import io
import time
from dataclasses import dataclass
from uuid import UUID, uuid4

from PIL import Image
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.demo import service as demo
from app.infrastructure.database import owner_session
from app.papers import arxiv, web_version
from app.papers.models import NO_PAGE, Block, BlockPicture, Paper
from app.papers.service import get_paper

ADDED_BY_ACCOUNT = 5
ADDED_BY_GUEST = 3
ADDED_PER_CONNECTION = 20  # A day. Deleting a paper does not give this back.
MAX_TEXT = 300_000  # Characters. About 80 pages.

PICTURE_SECONDS = 30
MAX_PICTURES = 60  # Files. A figure can have several.
MAX_PIXELS = 40_000_000
WIDTH, HEIGHT = 1200, 1500
GAP = 24
SMALL = 150_000  # Bytes. A larger picture is saved with 256 colors.
MAX_PICTURE_BYTES = 2_500_000  # For one paper.
SHOWN = 0.6  # The website shows pictures at this size. The same as in paper-picture.tsx.
FORMATS = ("PNG", "JPEG", "GIF")


@dataclass(frozen=True)
class Picture:
    png: bytes
    width: int
    height: int


def import_from_arxiv(user_id: UUID, link_or_id: str, visitor: str) -> tuple[Paper, bool]:
    arxiv_id = arxiv.read_arxiv_id(link_or_id)
    with owner_session(user_id) as db:
        existing = _find(db, user_id, arxiv_id)
        if existing:
            return existing, True
        _check_limit(db, user_id)
    message = "Too many papers were added from this internet connection today."
    demo.count_visitor("import", visitor, ADDED_PER_CONNECTION, message)
    demo.check_room()

    html = arxiv.download_web_version(arxiv_id)
    found = web_version.read(html.decode("utf-8", errors="replace")) if html else None
    if found is None:
        raise AppError(
            422,
            "NO_WEB_VERSION",
            "arXiv offers this paper only as a PDF, which the online version cannot read. "
            "You can still open it on arXiv.",
        )
    if sum(len(block.text) for block in found.blocks) > MAX_TEXT:
        raise AppError(422, "TOO_LONG", "This paper is too long for the free online version.")
    title, authors = arxiv.get_details(arxiv_id)
    pictures = _get_pictures(arxiv_id, found.blocks)

    with owner_session(user_id) as db:
        # Two requests at the same moment must not add it twice, or get past the limit.
        db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:name, 0))"),
            {"name": f"import:{user_id}"},
        )
        existing = _find(db, user_id, arxiv_id)
        if existing:
            return existing, True
        _check_limit(db, user_id)
        paper = Paper(
            id=uuid4(),
            owner_id=user_id,
            title=title or found.title or f"arXiv:{arxiv_id}",
            authors=authors,
            file_name=f"{arxiv_id.replace('/', '_')}.html",
            arxiv_id=arxiv_id,
            content_hash=hashlib.sha256(html).digest(),
            byte_count=len(html),
            status="ready",
        )
        db.add(paper)
        db.flush()
        _add_blocks(db, paper, found.blocks, pictures)
    return get_paper(user_id, paper.id), False


def _find(db: Session, user_id: UUID, arxiv_id: str) -> Paper | None:
    return db.scalar(
        select(Paper).where(Paper.owner_id == user_id, Paper.arxiv_id == arxiv_id).limit(1)
    )


def _check_limit(db: Session, user_id: UUID) -> None:
    # The papers that everybody starts with were PDFs, so they have a page count.
    added = db.scalar(
        select(func.count())
        .select_from(Paper)
        .where(Paper.owner_id == user_id, Paper.page_count.is_(None))
    )
    is_guest = demo.is_guest(db, user_id)
    most = ADDED_BY_GUEST if is_guest else ADDED_BY_ACCOUNT
    if added >= most:
        who = "A guest" if is_guest else "On this free server, an account"
        raise AppError(
            409,
            "LIBRARY_FULL",
            f"{who} can add {most} papers. Delete one that you added to make room.",
        )


def _add_blocks(
    db: Session, paper: Paper, blocks: list[web_version.WebBlock], pictures: dict[int, Picture]
) -> None:
    ids = [uuid4() for _ in blocks]
    db.add_all(
        Block(
            id=block_id,
            owner_id=paper.owner_id,
            paper_id=paper.id,
            position=position,
            kind=block.kind,
            level=block.level,
            text=block.text,
            caption=block.caption,
            page=NO_PAGE,
        )
        for position, (block_id, block) in enumerate(zip(ids, blocks, strict=True))
    )
    db.flush()  # The blocks must exist before their pictures.
    db.add_all(
        BlockPicture(block_id=ids[position], owner_id=paper.owner_id, **vars(picture))
        for position, picture in pictures.items()
    )


# --- Pictures


def _get_pictures(arxiv_id: str, blocks: list[web_version.WebBlock]) -> dict[int, Picture]:
    """By position. A picture that cannot be used is left out: its caption is still there."""
    deadline = time.monotonic() + PICTURE_SECONDS
    pictures: dict[int, Picture] = {}
    files = size = 0
    with arxiv.new_client() as client:
        for position, block in enumerate(blocks):
            files += len(block.images)
            if not block.images or files > MAX_PICTURES or time.monotonic() > deadline:
                continue
            contents = [
                arxiv.download_picture(client, arxiv_id, address) for address in block.images
            ]
            picture = make_picture([content for content in contents if content])
            if picture and size + len(picture.png) <= MAX_PICTURE_BYTES:
                pictures[position] = picture
                size += len(picture.png)
    return pictures


def make_picture(files: list[bytes]) -> Picture | None:
    """One PNG with all parts of a figure, in rows."""
    parts = [part for part in map(_open, files) if part]
    if not parts:
        return None
    columns = len(parts) if len(parts) <= 3 else 2 if len(parts) == 4 else 3
    rows = [parts[start : start + columns] for start in range(0, len(parts), columns)]
    lines = [_beside(row) for row in rows]
    width = max(line.width for line in lines)
    height = sum(line.height for line in lines) + GAP * (len(lines) - 1)
    whole = Image.new("RGB", (width, height), "white")
    top = 0
    for line in lines:
        whole.paste(line, ((width - line.width) // 2, top))
        top += line.height + GAP
    whole.thumbnail((WIDTH, HEIGHT))
    png = _save(whole)
    if len(png) > SMALL:
        png = min(png, _save(whole.quantize(256)), key=len)
    # A small picture is shown in its real size.
    scale = max(1.0, min(1 / SHOWN, WIDTH / whole.width))
    return Picture(png, round(whole.width * scale), round(whole.height * scale))


def _beside(parts: list[Image.Image]) -> Image.Image:
    """With the same height, next to each other, and not wider than needed."""
    if len(parts) == 1:
        return parts[0]
    height = min(max(part.height for part in parts), HEIGHT)
    widths = [max(1, round(part.width * height / part.height)) for part in parts]
    space = GAP * (len(parts) - 1)
    if sum(widths) + space > WIDTH:
        scale = (WIDTH - space) / sum(widths)
        height = max(1, round(height * scale))
        widths = [max(1, int(width * scale)) for width in widths]
    line = Image.new("RGB", (sum(widths) + space, height), "white")
    left = 0
    for part, width in zip(parts, widths, strict=True):
        line.paste(part.resize((width, height)), (left, 0))
        left += width + GAP
    return line


def _open(content: bytes) -> Image.Image | None:
    """The authors of the paper made this file, so it can be broken or much too large."""
    try:
        with Image.open(io.BytesIO(content), formats=FORMATS) as image:
            if image.width * image.height > MAX_PIXELS or min(image.size) < 1:
                return None
            image.draft("RGB", (WIDTH, HEIGHT))  # Loads a large JPEG in a smaller size.
            image.load()
            image.thumbnail((WIDTH, HEIGHT))
            layer = image.convert("RGBA")
    except Exception:  # Pillow raises many different errors for broken files.
        return None
    background = Image.new("RGBA", layer.size, "white")
    return Image.alpha_composite(background, layer).convert("RGB")


def _save(image: Image.Image) -> bytes:
    output = io.BytesIO()
    image.save(output, "PNG", optimize=True)
    return output.getvalue()
