"""Find the concepts of a paper, and sentences that mention two of them. No AI is involved."""

import re
from dataclasses import dataclass
from itertools import combinations

from app.concepts.passages import EXPLAINS
from app.concepts.terms import MARKED_KINDS, lexicon_for, simplify, without_references
from app.graph.taxonomy import known_concepts
from app.papers.models import Block

VERSION = 1  # Increase this after changing the word list or this file.

MIN_MENTIONS = 2  # Of concepts that only this paper knows. Rarer ones are often just names.
MAX_SENTENCES = 20  # In one AI request.
MAX_CONCEPTS = 3  # A sentence with more is often just a list of examples.
MAX_PER_CONCEPT = 4  # So that one frequent concept does not fill the whole request.
SENTENCE_LENGTH = range(40, 400)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z\d])")
NOT_LEARNED = "Measuring"  # "BLEU" next to "transformer" says nothing about learning.


@dataclass
class Mention:
    """A concept in a paper, with the best place to read about it."""

    key: str
    name: str
    count: int
    section: str
    page: int
    position: int


@dataclass(frozen=True)
class Sentence:
    first: str  # The names of two concepts.
    second: str
    quote: str
    section: str
    page: int
    position: int


def find_concepts(blocks: list[Block]) -> list[Mention]:
    lexicon = lexicon_for(blocks)
    mentions: dict[str, Mention] = {}
    best: dict[str, int] = {}
    for section, block in _readable(blocks):
        for found in lexicon.find(block.text):
            key = simplify(found.term)
            mention = mentions.setdefault(
                key, Mention(key, found.term, 0, section, block.page, block.position)
            )
            mention.count += 1
            # A place where the paper explains the concept is better than the first one.
            score = 2 * (key in simplify(section)) + bool(EXPLAINS.match(block.text, found.end))
            if score > best.setdefault(key, 0):
                best[key] = score
                mention.section, mention.page = section, block.page
                mention.position = block.position
    return [
        mention
        for mention in mentions.values()
        if mention.key in known_concepts() or mention.count >= MIN_MENTIONS
    ]


def find_sentences(blocks: list[Block], keys: set[str]) -> list[Sentence]:
    """One sentence for each pair of concepts that our own list does not connect yet."""
    lexicon = lexicon_for(blocks)
    pairs: dict[tuple[str, str], list[tuple[int, Sentence]]] = {}
    for section, block in _readable(blocks):
        for quote in SENTENCE_END.split(" ".join(block.text.split())):
            names = {simplify(found.term): found.term for found in lexicon.find(quote)}
            here = sorted(key for key in names if key in keys and _is_learned(key))
            if len(quote) not in SENTENCE_LENGTH or not 2 <= len(here) <= MAX_CONCEPTS:
                continue
            for first, second in combinations(here, 2):
                if not _is_connected(first, second):
                    sentence = Sentence(
                        names[first], names[second], quote, section, block.page, block.position
                    )
                    # In a sentence with many concepts, two of them may have little in common.
                    pairs.setdefault((first, second), []).append((len(here), sentence))
    chosen: list[Sentence] = []
    used: dict[str, int] = {}
    for pair, found in sorted(pairs.items(), key=lambda item: -len(item[1])):
        if len(chosen) < MAX_SENTENCES and all(used.get(k, 0) < MAX_PER_CONCEPT for k in pair):
            chosen.append(min(found, key=lambda item: (item[0], len(item[1].quote)))[1])
            for key in pair:
                used[key] = used.get(key, 0) + 1
    return chosen


def _readable(blocks: list[Block]):
    section = ""
    for block in without_references(blocks):
        if block.kind in ("title", "heading"):
            section = block.text[:200]
        elif block.kind in MARKED_KINDS:
            yield section, block


def _is_learned(key: str) -> bool:
    concept = known_concepts().get(key)
    return concept is None or concept.subject != NOT_LEARNED


def _is_connected(first: str, second: str) -> bool:
    known = known_concepts()
    return any(a in known and b in known[a].needs for a, b in ((first, second), (second, first)))
