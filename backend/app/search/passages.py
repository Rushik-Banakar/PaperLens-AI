"""Cut a paper into passages that are small enough to search and to send to an AI model."""

import re
from collections.abc import Callable
from dataclasses import dataclass

from app.concepts.terms import without_references
from app.papers.models import Block

PASSAGE_TOKENS = 350  # The embedding model reads at most 512, including the section name.
OVERLAP_TOKENS = 50  # Only where a long paragraph is cut in the middle.
LONG_LINE = re.compile(r"-{4,}")  # Between the header and the rows of a table.
REFERENCE_MARK = re.compile(r"\s*\[\d+(?:\s*[,\u2013-]\s*\d+)*\]")


@dataclass(frozen=True)
class Passage:
    position: int  # The first and the last block it comes from.
    last_position: int
    page: int
    section: str
    text: str


def build_passages(blocks: list[Block], count_tokens: Callable[[str], int]) -> list[Passage]:
    """Passages in reading order. A passage never crosses into another section."""
    from langchain_text_splitters import RecursiveCharacterTextSplitter  # A slow import.

    splitter = RecursiveCharacterTextSplitter(
        separators=["\n", ". ", "; ", ", ", " ", ""],
        keep_separator="end",
        chunk_size=PASSAGE_TOKENS,
        chunk_overlap=OVERLAP_TOKENS,
        length_function=count_tokens,
    )
    passages: list[Passage] = []
    waiting: list[tuple[Block, str]] = []  # Short blocks that still fit into one passage.
    size = 0
    section = ""

    def finish() -> None:
        nonlocal size
        if waiting:
            first, last = waiting[0][0], waiting[-1][0]
            text = "\n".join(text for _, text in waiting)
            passages.append(Passage(first.position, last.position, first.page, section, text))
            waiting.clear()
        size = 0

    for block in without_references(blocks):
        if block.kind in ("title", "heading"):
            finish()
            section = block.text[:200]
            continue
        content = LONG_LINE.sub("---", block.text) if block.kind == "table" else block.text
        text = "\n".join(part for part in (block.caption, content) if part.strip())
        if not text:
            continue
        tokens = count_tokens(text)
        if size + tokens > PASSAGE_TOKENS or block.kind == "table":
            finish()
        if tokens > PASSAGE_TOKENS:
            parts = (
                _cut_table(block.caption, content, count_tokens) if block.kind == "table" else []
            )
            for part in parts or splitter.split_text(text):
                passages.append(Passage(block.position, block.position, block.page, section, part))
            continue
        waiting.append((block, text))
        size += tokens
        if block.kind == "table":
            finish()
    finish()
    return passages


def _cut_table(caption: str, table: str, count_tokens: Callable[[str], int]) -> list[str]:
    """Every part starts with the caption and the column names, or its numbers mean nothing.

    Returns nothing if that is not possible, for example because of a very long row.
    """
    lines = table.split("\n")
    header = 2 if len(lines) > 2 and lines[1].startswith("|--") else 1
    start = "\n".join([caption, *lines[:header]]).strip()
    space = PASSAGE_TOKENS - count_tokens(start)
    parts: list[list[str]] = [[]]
    size = 0
    for row in lines[header:]:
        tokens = count_tokens(row)
        if tokens > space:
            return []
        if size + tokens > space:
            parts.append([])
            size = 0
        parts[-1].append(row)
        size += tokens
    return ["\n".join([start, *rows]) for rows in parts]


def for_prompt(text: str) -> str:
    """Without marks like "[12]", which the model could mistake for our own source numbers."""
    return " ".join(REFERENCE_MARK.sub("", text).split())
