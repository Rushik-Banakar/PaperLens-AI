"""The hand-written knowledge about concepts, which is the same for all users.

The names and subjects come from the word list that the reader uses. A second file says what
a concept means and what to understand before it.
"""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.concepts import terms
from app.concepts.terms import simplify

OWN_SUBJECT = "From your papers"  # For concepts that are not in the word list.


@dataclass(frozen=True)
class KnownConcept:
    key: str
    name: str
    subject: str
    meaning: str = ""
    needs: tuple[str, ...] = ()  # Keys of the concepts to understand first.


@lru_cache
def known_concepts() -> dict[str, KnownConcept]:
    concepts = {}
    subject = ""
    # The comments in the word list are the subjects. Those before the first empty line are not.
    _, _, lists = _read(Path(terms.__file__).with_name("glossary.txt")).partition("\n\n")
    for line in lists.splitlines():
        if line.startswith("# "):
            subject = line.removeprefix("# ")
        elif line:
            name = line.split("|")[0].strip()
            concepts[simplify(name)] = KnownConcept(simplify(name), name, subject)
    for line in _read(Path(__file__).with_name("prerequisites.txt")).splitlines():
        if line and not line.startswith("#"):
            name, needs, meaning = (part.strip() for part in line.split("|"))
            before = concepts[simplify(name)]
            keys = tuple(simplify(need) for need in needs.split(";") if need.strip())
            concepts[before.key] = KnownConcept(
                before.key, before.name, before.subject, meaning, keys
            )
    return concepts


@lru_cache
def subjects() -> list[str]:
    return [*dict.fromkeys(concept.subject for concept in known_concepts().values()), OWN_SUBJECT]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")
