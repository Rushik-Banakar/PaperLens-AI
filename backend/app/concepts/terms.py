"""Find technical terms in a paper with a word list. No AI is involved, so this always works."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.papers.models import Block

WORD = re.compile(r"[^\W_]+")
GAP = re.compile(r"[\s\-\u2010-\u2013]+")  # What may stand between two words of one term.
SHORT_FORM = re.compile(r"\(([A-Z][A-Za-z]*[A-Z])s?\)")  # The "(LSTM)" after a full name.
REFERENCES = re.compile(r"[\dIVX.\s]*(references|bibliography)\s*$", re.IGNORECASE)
MARKED_KINDS = ("paragraph", "list_item")


@dataclass(frozen=True)
class Found:
    """A term in a text. Offsets count Unicode characters."""

    term: str
    start: int
    end: int


@dataclass(frozen=True)
class Mark:
    term: str
    position: int
    start: int
    end: int


def simplify(text: str) -> str:
    """The same key for "Self-Attention" and "self attention"."""
    return " ".join(WORD.findall(text)).lower()


class Lexicon:
    """Terms and their other names."""

    def __init__(self) -> None:
        # key -> (name of the concept, exact spelling if capital letters matter)
        self._names: dict[str, tuple[str, str | None]] = {}
        self._longest = 1

    def copy(self) -> "Lexicon":
        other = Lexicon()
        other._names, other._longest = dict(self._names), self._longest
        return other

    def add(self, term: str, names: Iterable[str], replace: bool = False) -> None:
        for name in names:
            words = WORD.findall(name)
            exact = " ".join(words) if name != name.lower() else None
            if replace or simplify(name) not in self._names:
                self._names[simplify(name)] = (term, exact)
            self._longest = max(self._longest, len(words))

    def resolve(self, text: str) -> str:
        """The name of the concept, or the text itself if the concept is unknown."""
        text = " ".join(text.split())
        return self._look_up(WORD.findall(text), ignore_case=True) or text

    def knows(self, text: str) -> bool:
        return self._look_up(WORD.findall(text), ignore_case=True) is not None

    def find(self, text: str) -> list[Found]:
        """All terms from left to right. A longer term wins over a shorter one inside it."""
        words = list(WORD.finditer(text))
        found, index = [], 0
        while index < len(words):
            size = self._match(text, words, index)
            if size:
                part = words[index : index + size]
                term = self._look_up([word[0] for word in part])
                found.append(Found(term, part[0].start(), part[-1].end()))
            index += size or 1
        return found

    def _match(self, text: str, words: list[re.Match], index: int) -> int:
        start = words[index].start()
        # The "attention" in "co-attention" is a different concept.
        if start >= 2 and text[start - 1] == "-" and text[start - 2].isalnum():
            return 0
        size = 1
        while (
            size < self._longest
            and index + size < len(words)
            and GAP.fullmatch(text, words[index + size - 1].end(), words[index + size].start())
        ):
            size += 1
        for length in range(size, 0, -1):
            if self._look_up([word[0] for word in words[index : index + length]]):
                return length
        return 0

    def _look_up(self, words: list[str], ignore_case: bool = False) -> str | None:
        spelled = " ".join(words)
        for candidate in (spelled, spelled.removesuffix("s")):
            term, exact = self._names.get(candidate.lower(), (None, None))
            if term and (ignore_case or exact is None or exact == candidate):
                return term
        return None


@lru_cache
def glossary() -> Lexicon:
    lexicon = Lexicon()
    for names in _read_glossary():
        lexicon.add(names[0], names)
    return lexicon


def glossary_terms() -> list[str]:
    return [names[0] for names in _read_glossary()]


def _read_glossary() -> list[list[str]]:
    """A line has the name of a concept and its other names."""
    lines = Path(__file__).with_name("glossary.txt").read_text(encoding="utf-8").splitlines()
    return [
        [name.strip() for name in line.split("|")]
        for line in lines
        if line and not line.startswith("#")
    ]


def lexicon_for(blocks: Iterable[Block]) -> Lexicon:
    """The glossary, plus the short forms this paper introduces, like "Gated Unit (GU)"."""
    lexicon = glossary().copy()
    for block in blocks:
        for match in SHORT_FORM.finditer(block.text):
            if full_name := _full_name(block.text[: match.start()], match[1]):
                term = lexicon.resolve(full_name)
                lexicon.add(term, [full_name])
                # The paper knows best what its own short form means.
                lexicon.add(term, [match[1]], replace=True)
    return lexicon


def _full_name(before: str, short: str) -> str | None:
    """The words directly before the bracket, if their first letters spell the short form."""
    words = list(WORD.finditer(before))[-len(short) :]
    if "".join(word[0][0] for word in words).lower() != short.lower():
        return None
    return " ".join(before[words[0].start() :].split())


def without_references(blocks: Iterable[Block]) -> list[Block]:
    kept, skipping = [], False
    for block in blocks:
        if block.kind == "heading":
            skipping = bool(REFERENCES.match(block.text))
        if not skipping:
            kept.append(block)
    return kept


def mark_terms(blocks: list[Block], lexicon: Lexicon, hidden: set[str]) -> list[Mark]:
    """Mark each term once per section. Marking every mention would make reading tiring."""
    marks, seen = [], set()
    for block in without_references(blocks):
        if block.kind == "heading":
            seen = set()
        if block.kind not in MARKED_KINDS:
            continue
        for found in lexicon.find(block.text):
            if found.term not in seen and simplify(found.term) not in hidden:
                seen.add(found.term)
                marks.append(Mark(found.term, block.position, found.start, found.end))
    return marks
