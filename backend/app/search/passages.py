"""Cut a paper into passages that are small enough to search and to send to an AI model."""

import re
from collections.abc import Callable
from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.concepts.terms import without_references
from app.papers.models import Block

PASSAGE_TOKENS = 350  # The embedding model reads at most 512, including the section name.
OVERLAP_TOKENS = 50  # Only where a long paragraph is cut in the middle.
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
        text = "\n".join(part for part in (block.caption, block.text) if part.strip())
        if not text:
            continue
        tokens = count_tokens(text)
        if size + tokens > PASSAGE_TOKENS or block.kind == "table":
            finish()
        if tokens > PASSAGE_TOKENS:
            for part in splitter.split_text(text):
                passages.append(Passage(block.position, block.position, block.page, section, part))
            continue
        waiting.append((block, text))
        size += tokens
        if block.kind == "table":
            finish()
    finish()
    return passages


def for_prompt(text: str) -> str:
    """Without marks like "[12]", which the model could mistake for our own source numbers."""
    return " ".join(REFERENCE_MARK.sub("", text).split())
