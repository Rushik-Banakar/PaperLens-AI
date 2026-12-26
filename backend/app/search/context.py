"""The text of a paper that helps to explain one equation, figure or table."""

import json
from collections.abc import Iterable
from uuid import UUID

from pydantic import BaseModel

from app.concepts.passages import Passage
from app.concepts.terms import without_references
from app.papers.models import Block, Paper
from app.search.indexer import VERSION
from app.search.passages import for_prompt
from app.search.service import find

PASSAGE_LENGTH = 1000
FOUND_LENGTH = 1500
MAX_CHARACTERS = 8_000
READABLE = ("paragraph", "list_item", "footnote", "equation")


class Place(BaseModel):
    """Where the paper says something."""

    section: str
    page: int
    position: int


def find_sections(blocks: Iterable[Block]) -> dict[int, str]:
    """The heading above each block."""
    sections, section = {}, ""
    for block in blocks:
        if block.kind == "heading":
            section = block.text[:200]
        sections[block.position] = section
    return sections


def find_context(
    user_id: UUID,
    paper: Paper,
    blocks: list[Block],
    target: Block,
    query: str,
    near: int,
    first: Iterable[Passage] = (),
) -> list[Passage]:
    """The most useful passages in reading order: "first", then the blocks around the target
    ("near" on each side), then what the search finds."""
    sections = find_sections(blocks)
    readable = [b for b in without_references(blocks) if b.kind in READABLE and b.text]
    before = [b for b in readable if b.position < target.position][-near:]
    after = [b for b in readable if b.position > target.position][:near]
    passages = list(first)
    for b in [*before, *after]:
        if b.position not in {passage.position for passage in passages}:
            text = b.text[:PASSAGE_LENGTH]
            passages.append(Passage(b.position, b.page, sections[b.position], text))
    if paper.indexed_version == VERSION:
        known = {passage.position for passage in passages} | {target.position}
        for hit in find(user_id, [paper.id], query, 6):
            if not known & set(range(hit.position, hit.last_position + 1)):
                text = hit.text[:FOUND_LENGTH]
                passages.append(Passage(hit.position, hit.page, hit.section, text))
    chosen, size = [], 0
    for passage in passages:
        if size + len(passage.text) <= MAX_CHARACTERS:
            chosen.append(passage)
            size += len(passage.text)
    return sorted(chosen, key=lambda passage: passage.position)


def place_of(number: int | None, passages: list[Passage]) -> Place | None:
    """The place of a passage that the model named by its number, if we really sent it."""
    if number is None or not 1 <= number <= len(passages):
        return None
    passage = passages[number - 1]
    return Place(section=passage.section, page=passage.page, position=passage.position)


def as_json(title: str, passages: list[Passage], **more) -> str:
    """The user message for the model."""
    numbered = [
        {"number": number, "section": passage.section, "text": for_prompt(passage.text)}
        for number, passage in enumerate(passages, start=1)
    ]
    data = {"paper": title[:300], "passages": numbered} | more
    return json.dumps(data, ensure_ascii=False)
