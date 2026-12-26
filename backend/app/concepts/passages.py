"""Choose the passages of a paper that tell the most about a term."""

import re
from dataclasses import dataclass

from app.concepts.terms import Lexicon, simplify, without_references
from app.papers.models import Block

MAX_PASSAGES = 5
PASSAGE_LENGTH = 700  # Characters. Five passages are about 1,000 tokens.
TEXT_KINDS = ("paragraph", "list_item", "footnote")
CAPTION_KINDS = ("figure", "table")

# Words that often follow a term where the paper explains it.
EXPLAINS = re.compile(
    r"\s*(?:\([^)]*\)\s*)?(?:is|are|means|refers|allows|consists|computes|maps|uses|has)\b", re.I
)


@dataclass(frozen=True)
class Passage:
    position: int
    page: int
    section: str
    text: str


def find_passages(
    blocks: list[Block], lexicon: Lexicon, term: str, position: int | None
) -> list[Passage]:
    """The best passages in reading order. The one the user is reading always comes along."""
    scored: list[tuple[int, Passage]] = []
    section = ""
    for block in without_references(blocks):
        if block.kind == "heading":
            section = block.text
        text = block.text if block.kind in TEXT_KINDS else ""
        if block.kind in CAPTION_KINDS:
            text = block.caption
        if not text:
            continue
        places = [found for found in lexicon.find(text) if found.term == term]
        is_here = block.position == position
        if not places and not is_here:
            continue
        score = min(len(places), 3)
        score += 3 * any(EXPLAINS.match(text, place.end) for place in places)
        score += 3 * (simplify(term) in simplify(section))
        score += 100 * is_here
        center = places[0].start if places else max(text.find(term), 0)
        passage = Passage(block.position, block.page, section[:200], _cut(text, center))
        scored.append((score, passage))
    best = sorted(scored, key=lambda item: -item[0])[:MAX_PASSAGES]
    return sorted((passage for _, passage in best), key=lambda passage: passage.position)


def _cut(text: str, center: int) -> str:
    """A part of a long text around the term, cut between words."""
    if len(text) <= PASSAGE_LENGTH:
        return text
    start = max(0, min(center - PASSAGE_LENGTH // 3, len(text) - PASSAGE_LENGTH))
    part = text[start : start + PASSAGE_LENGTH]
    if start > 0:
        part = "…" + part.split(" ", 1)[-1]
    if start + PASSAGE_LENGTH < len(text):
        part = part.rsplit(" ", 1)[0] + "…"
    return part
