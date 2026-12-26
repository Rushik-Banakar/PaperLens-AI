"""Finds the figures and tables of a paper, and the text that talks about them. No AI here."""

import re
from collections import Counter
from dataclasses import dataclass, replace

from app.concepts.passages import Passage, cut
from app.concepts.terms import without_references
from app.papers.models import Block
from app.search.context import find_sections

KINDS = ("figure", "table")
LABEL = re.compile(r"\s*(Figure|Fig|Table)\.?\s*((?:[A-Z]\.?)?\d+(?:\.\d+)?|[IVX]+)\b", re.I)
CAPTION = re.compile(LABEL.pattern + r"\s*[.:|]", re.I)  # Not "Table 2 shows".
ARTICLE_START = re.compile(r"(?:[\dIVX]+\.?\s+)?(?:abstract|introduction)\b", re.I)
EQUATION_NUMBER = re.compile(r"\((\d{1,3}[a-z]?|[A-Z]\.\d{1,3})\)\s*$")
MAX_MENTIONS = 6


@dataclass(frozen=True)
class Figure:
    block: Block
    label: str  # "Figure 2", or empty if the paper gives it no number.
    caption: str
    section: str
    part: int = 0  # 1, 2, ... if the PDF has several pictures with one caption.


@dataclass(frozen=True)
class Equation:
    position: int
    page: int
    section: str
    number: str


def find_figures(blocks: list[Block], with_picture: set[int]) -> list[Figure]:
    """In reading order. "with_picture" has the positions of blocks that have a picture."""
    starts = (b.position for b in blocks if b.page <= 2 and ARTICLE_START.match(b.text))
    start = next(starts, 0)
    sections = find_sections(blocks)
    all_of_them = [b for b in blocks if b.kind in KINDS]
    captions = _find_captions(blocks, all_of_them)
    figures = []
    for block in all_of_them:
        if block.position not in with_picture and not (block.kind == "table" and block.text):
            continue
        caption = captions[block.position]
        if not caption and block.position < start:
            continue  # Such as a list of authors that looks like a table.
        figures.append(Figure(block, _label_of(caption), caption, sections[block.position]))
    counts = Counter(figure.label for figure in figures if figure.label)
    seen: Counter[str] = Counter()
    for index, figure in enumerate(figures):
        if counts[figure.label] > 1:
            seen[figure.label] += 1
            figures[index] = replace(figure, part=seen[figure.label])
    return figures


def find_mentions(blocks: list[Block], figure: Figure) -> list[Passage]:
    """Passages that name this figure, like "as Figures 3 and 4 show"."""
    if not figure.label:
        return []
    word, number = figure.label.split(" ")
    words = "Figures?|Figs?" if word == "Figure" else "Tables?"
    others = r"(?:[\w.()]{1,6}\s*(?:,\s*(?:and|or|&)?|and|&|or|to|-|–)\s*){0,6}"
    pattern = re.compile(rf"\b(?:{words})\.?\s*{others}{re.escape(number)}(?![\d]|\.\d)", re.I)
    sections = find_sections(blocks)
    return [
        Passage(b.position, b.page, sections[b.position], cut(b.text, match.start()))
        for b in without_references(blocks)
        if b.kind in ("paragraph", "list_item", "footnote") and (match := pattern.search(b.text))
    ][:MAX_MENTIONS]


def find_equations(blocks: list[Block], sections: set[str]) -> list[Equation]:
    """The first equations in these sections."""
    section_of = find_sections(blocks)
    found = []
    for block in blocks:
        section = section_of[block.position]
        if block.kind == "equation" and section and section in sections:
            match = EQUATION_NUMBER.search(block.text)
            number = match[1] if match else ""
            found.append(Equation(block.position, block.page, section, number))
    return found[:4]


def _label_of(caption: str) -> str:
    match = LABEL.match(caption)
    if not match:
        return ""
    word = "Table" if match[1].lower() == "table" else "Figure"
    return f"{word} {match[2]}"


def _find_captions(blocks: list[Block], figures: list[Block]) -> dict[int, str]:
    """The PDF reader sometimes misses a caption, or gives it to the wrong neighbor."""
    captions = {block.position: block.caption for block in figures}
    for block in figures:
        # "Figure 4" below a table, next to a figure without a caption, belongs to the figure.
        if _kind_of(block.caption) not in (None, block.kind):
            for other in _neighbors(block, figures, 3):
                if other.kind != block.kind and not captions[other.position]:
                    captions[other.position], captions[block.position] = block.caption, ""
                    break
    for block in figures:
        if not captions[block.position]:
            texts = [b.text for b in _neighbors(block, blocks, 2) if b.kind == "paragraph"]
            own = (t for t in texts if CAPTION.match(t) and _kind_of(t) == block.kind)
            captions[block.position] = next(own, "")
    found = dict(captions)
    for block in figures:
        # Two pictures side by side often share a caption, but only one of them has it here.
        if not found[block.position]:
            near = (
                found[b.position] for b in _neighbors(block, figures, 2) if b.kind == block.kind
            )
            captions[block.position] = next((caption for caption in near if caption), "")
    return captions


def _neighbors(block: Block, others: list[Block], distance: int) -> list[Block]:
    """On the same page, the nearest first."""
    near = [
        other
        for other in others
        if other.page == block.page and 0 < abs(other.position - block.position) <= distance
    ]
    return sorted(near, key=lambda other: abs(other.position - block.position))


def _kind_of(caption: str) -> str | None:
    label = _label_of(caption)
    return label.split(" ")[0].lower() if label else None
