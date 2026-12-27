"""The graph itself: put it together, choose a part that fits on a screen, plan a path.

Nothing here uses the database, so it is easy to test.
"""

from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Literal
from uuid import UUID

from app.graph.taxonomy import OWN_SUBJECT, known_concepts

Status = Literal["unknown", "learning", "understood"]
Kind = Literal["needs", "related"]
# "list": from our hand-written list. "paper": the AI read it in a sentence of a paper.
# "ai": the AI said so without a source.
Origin = Literal["list", "paper", "ai"]
TRUST: dict[Origin, int] = {"list": 0, "paper": 1, "ai": 2}

MAX_SHOWN = 24  # More concepts are hard to read on one screen.
MAX_STEPS = 30


@dataclass(frozen=True)
class PaperMention:
    paper_id: UUID
    title: str
    count: int
    section: str
    page: int
    position: int


@dataclass
class Concept:
    key: str
    name: str
    subject: str = OWN_SUBJECT
    meaning: str = ""
    is_meaning_by_ai: bool = False
    status: Status = "unknown"
    needs_review: bool = False  # "Understood", but the user said so long ago.
    papers: list[PaperMention] = field(default_factory=list)

    @property
    def is_known(self) -> bool:
        return self.status == "understood" and not self.needs_review

    @property
    def mentions(self) -> int:
        return sum(paper.count for paper in self.papers)


@dataclass(frozen=True)
class Proof:
    """Why there is a connection: a sentence of a paper, or a reason the AI gave."""

    text: str
    paper_id: UUID | None = None
    title: str = ""
    section: str = ""
    page: int = 0
    position: int = 0


@dataclass
class Edge:
    """For "needs", "first" is the concept to learn first and "then" is built on it."""

    first: str
    then: str
    kind: Kind
    origin: Origin
    proofs: list[Proof] = field(default_factory=list)


@dataclass(frozen=True)
class Step:
    key: str
    reason: str | None  # The key of the concept that needs this one.
    is_certain: bool


@dataclass(frozen=True)
class Path:
    steps: list[Step]
    skipped: list[str]  # Already understood.
    loops: list[tuple[str, str]]  # Connections left out because they lead back.


class Graph:
    def __init__(self) -> None:
        self.concepts = {
            known.key: Concept(known.key, known.name, known.subject, known.meaning)
            for known in known_concepts().values()
        }
        self._edges: dict[frozenset[str], Edge] = {}
        for known in known_concepts().values():
            for need in known.needs:
                self.connect(Edge(need, known.key, "needs", "list"))

    def add(self, key: str, name: str) -> Concept:
        return self.concepts.setdefault(key, Concept(key, name))

    def connect(self, new: Edge) -> None:
        """There is one connection for each pair. The more trusted source decides its kind."""
        if new.first == new.then or not {new.first, new.then} <= self.concepts.keys():
            return
        pair = frozenset((new.first, new.then))
        old = self._edges.get(pair)
        if old is None or TRUST[new.origin] < TRUST[old.origin]:
            self._edges[pair] = new
        elif (old.first, old.then, old.kind) == (new.first, new.then, new.kind):
            old.proofs.extend(new.proofs)

    @property
    def edges(self) -> list[Edge]:
        return list(self._edges.values())

    def edges_between(self, keys: Iterable[str]) -> list[Edge]:
        shown = set(keys)
        return [edge for pair, edge in self._edges.items() if pair <= shown]

    def needs(self, key: str) -> list[Edge]:
        """What to learn before this concept, the most trusted connections first."""
        found = [e for e in self._edges.values() if e.then == key and e.kind == "needs"]
        return sorted(found, key=lambda edge: TRUST[edge.origin])

    def leads_to(self, key: str) -> list[Edge]:
        return [e for e in self._edges.values() if e.first == key and e.kind == "needs"]

    def related(self, key: str) -> list[Edge]:
        return [e for e in self._edges.values() if e.kind == "related" and key in (e.first, e.then)]

    def around(self, center: str) -> tuple[list[str], int]:
        """The nearest concepts: two steps back, one step ahead. "seen" stops endless loops."""
        seen = {center: 0}
        waiting = deque([(center, 0)])
        while waiting:
            key, steps = waiting.popleft()
            near = [edge.first for edge in self.needs(key)] if steps < 2 else []
            if steps == 0:
                near += [edge.then for edge in self.leads_to(key)]
                near += [e.then if e.first == key else e.first for e in self.related(key)]
            for other in near:
                if other not in seen:
                    seen[other] = steps + 1
                    waiting.append((other, steps + 1))
        ranked = sorted(seen, key=lambda key: (seen[key], -self.concepts[key].mentions))
        return ranked[:MAX_SHOWN], len(ranked)

    def overview(self, is_wanted: Callable[[Concept], bool]) -> tuple[list[str], int]:
        """The most important concepts of the papers. Connected ones tell more than others."""
        wanted = {c.key: c for c in self.concepts.values() if c.papers and is_wanted(c)}
        connected = self._ordered(wanted)
        ranked = sorted(
            wanted,
            key=lambda key: (key not in connected, -len(wanted[key].papers), -wanted[key].mentions),
        )
        shown, others = ranked[:MAX_SHOWN], ranked[MAX_SHOWN:]
        # Give the place of a concept that stands alone here to one with a connection.
        for _ in range(MAX_SHOWN):
            linked = self._ordered(shown)
            alone = next((key for key in reversed(shown) if key not in linked), None)
            better = next((key for key in others if key in self._ordered([key, *linked])), None)
            if alone is None or better is None:
                break
            shown[shown.index(alone)] = better
            others.remove(better)
        return shown, len(ranked)

    def _ordered(self, keys: Iterable[str]) -> set[str]:
        """Those of the concepts that need, or lead to, another one of them."""
        edges = [edge for edge in self.edges_between(keys) if edge.kind == "needs"]
        return {key for edge in edges for key in (edge.first, edge.then)}

    def path_to(self, goal: str) -> Path:
        """Everything to learn before the goal, in order. Understood concepts end a branch."""
        steps: list[Step] = []
        skipped: list[str] = []
        loops: list[tuple[str, str]] = []
        done: set[str] = set()
        open_keys: set[str] = set()  # We are still planning what these need.

        def visit(key: str, reason: str | None, is_certain: bool) -> None:
            if key in done:
                return
            if reason and self.concepts[key].is_known:
                done.add(key)
                skipped.append(key)
                return
            open_keys.add(key)
            for edge in self.needs(key):
                if edge.first in open_keys:
                    loops.append((edge.first, key))
                else:
                    visit(edge.first, key, edge.origin != "ai")
            open_keys.remove(key)
            done.add(key)
            steps.append(Step(key, reason, is_certain))

        visit(goal, None, True)
        return Path(steps[-MAX_STEPS:], skipped, loops)
