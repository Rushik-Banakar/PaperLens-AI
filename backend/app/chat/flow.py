"""The steps from a question to a checked answer, as a LangGraph graph.

    search -> (weak result, first time) -> rephrase -> search again
           -> (mode "sources")          -> look_outside
           -> write -> check

Steps report their progress with "stream_writer", so the user sees it live.
"""

import re
import threading
from dataclasses import dataclass, field
from typing import Literal, TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from app.ai import gateway
from app.chat import prompt
from app.concepts.terms import lexicon_for
from app.core.errors import AppError
from app.papers import arxiv
from app.papers.models import Block, Paper
from app.search import local_models
from app.search import service as search_service
from app.search.service import Hit

FROM_PAPER = 6  # Passages. Together about 2,000 tokens, because of the free plan's limit.
FROM_OUTSIDE = 2  # From the library, and the same number from arXiv.
WEAK = -4.0  # A best score below this means that the search probably missed the point.
USEFUL = 0.0  # Passages from other papers must really fit.
CLOSE = 0.75  # The same limit for "compare", when there is no score of the ranking model.


class State(TypedDict, total=False):
    question: str
    query: str  # What we search for.
    rephrased: bool
    hits: list[Hit]
    outside: list[dict]
    notice: str | None
    answer: str
    found: bool
    follow_ups: list[str]
    sources: list[dict]
    model: str


@dataclass
class Context:
    """What the steps need to know, but never change."""

    user_id: UUID
    level: str
    paper: Paper
    blocks: list[Block]
    other_papers: dict[UUID, str]  # ID -> title. Empty in the mode "paper".
    history: list[dict]
    selected: dict | None
    mode: Literal["paper", "sources"]
    stop: threading.Event = field(default_factory=threading.Event)
    reader: prompt.AnswerReader = field(default_factory=prompt.AnswerReader)


def search(state: State, runtime: Runtime[Context]) -> State:
    runtime.stream_writer({"type": "stage", "stage": "searching"})
    context = runtime.context
    found = search_service.search_paper(
        context.user_id, context.paper.id, state["query"], FROM_PAPER
    )
    if not state.get("hits"):
        return {"hits": found}
    # After rephrasing, keep the best of both searches.
    best = {hit.id: hit for hit in state.get("hits", [])}
    for hit in found:
        if hit.id not in best or (hit.score or 0) > (best[hit.id].score or 0):
            best[hit.id] = hit
    hits = sorted(best.values(), key=lambda hit: -(hit.score or 0))
    return {"hits": hits[:FROM_PAPER]}


def after_search(state: State, runtime: Runtime[Context]) -> str:
    hits = state["hits"]
    is_weak = not hits or (hits[0].score is not None and hits[0].score < WEAK)
    if is_weak and not state["rephrased"] and not runtime.context.stop.is_set():
        return "rephrase"
    return "look_outside" if runtime.context.mode == "sources" else "write"


def rephrase(state: State, runtime: Runtime[Context]) -> State:
    runtime.stream_writer({"type": "stage", "stage": "rephrasing"})
    context = runtime.context
    content = prompt.rephrase_content(state["question"], context.paper.title, context.history)
    try:
        better, _ = gateway.ask(
            context.user_id, "rephrase", prompt.REPHRASE, content, prompt.Rephrased
        )
    except AppError:  # The first search result still has to do.
        return {"rephrased": True}
    return {"rephrased": True, "query": better.query}


def look_outside(state: State, runtime: Runtime[Context]) -> State:
    """Find passages in the user's other papers and abstracts on arXiv."""
    runtime.stream_writer({"type": "stage", "stage": "looking_outside"})
    context, query = runtime.context, state["query"]
    outside: list[dict] = []
    if context.other_papers:
        hits = search_service.search(
            context.user_id, list(context.other_papers), query, FROM_OUTSIDE
        )
        scores = None if any(hit.score is None for hit in hits) else [hit.score for hit in hits]
        outside += [
            _source("library", context.other_papers[hit.paper_id], hit)
            for hit in _fitting(query, hits, [hit.text for hit in hits], scores)
        ]
    # Only well-known technical terms leave this server, not the question.
    terms = list(dict.fromkeys(f.term for f in lexicon_for(context.blocks).find(query)))[:2]
    if not terms:
        return {"outside": outside}
    try:
        abstracts = [
            abstract
            for abstract in arxiv.search(terms, limit=6)
            if abstract.arxiv_id != (context.paper.arxiv_id or "").split("v")[0]
        ]
    except AppError:
        return {"outside": outside, "notice": "arXiv did not answer, so it was not searched."}
    texts = [f"{abstract.title}\n{abstract.text}" for abstract in abstracts]
    scores = local_models.rate(query, texts, search_service.RATING_SECONDS)
    outside += [
        {
            "kind": "arxiv",
            "title": abstract.title,
            "paper_id": None,
            "arxiv_id": abstract.arxiv_id,
            "section": "Abstract",
            "page": None,
            "position": None,
            "last_position": None,
            "text": abstract.text[:1500],
        }
        for abstract in _fitting(query, abstracts, texts, scores)[:FROM_OUTSIDE]
    ]
    return {"outside": outside}


def _fitting(query: str, found: list, texts: list[str], scores: list[float] | None) -> list:
    """Only what really fits the question, best first."""
    least = USEFUL
    if scores is None:  # The online demo has no ranking model, or the computer is too busy.
        scores, least = local_models.compare(query, texts), CLOSE
    rated = sorted(zip(scores, found, strict=True), key=lambda pair: -pair[0])
    return [item for score, item in rated if score > least]


def write(state: State, runtime: Runtime[Context]) -> State:
    runtime.stream_writer({"type": "stage", "stage": "writing"})
    context, reader = runtime.context, runtime.context.reader
    passages = _all_passages(state, context)

    def on_text(piece: str) -> bool:
        if text := reader.feed(piece):
            runtime.stream_writer({"type": "text", "text": text})
        return not context.stop.is_set()

    model = gateway.write(
        context.user_id,
        "answer",
        prompt.answer_instructions(context.level),
        prompt.answer_content(
            state["question"],
            context.paper.title,
            context.history,
            context.selected and context.selected["quote"],
            passages,
        ),
        on_text,
    )
    return {"model": model}


def check(state: State, runtime: Runtime[Context]) -> State:
    """Keep only sources that we really sent, and find the exact place of each one."""
    context, reader = runtime.context, runtime.context.reader
    passages = _all_passages(state, context)
    answer, numbers = prompt.check_marks(reader.answer, len(passages))
    sources = []
    for number in numbers:
        passage = passages[number - 1]
        source = {key: value for key, value in passage.items() if key not in _INTERNAL}
        source["quote"] = passage["text"][:200]
        if passage["kind"] == "paper":
            source |= _best_block(context.blocks, passage, _statement(answer, number))
        sources.append(source | {"number": number})
    return {
        "answer": answer,
        "found": reader.was_found,
        "follow_ups": reader.follow_ups,
        "sources": sources,
    }


_INTERNAL = ("text", "last_position")


def _all_passages(state: State, context: Context) -> list[dict]:
    """In the order of their numbers. The passage that the user selected comes first."""
    passages = [_source("paper", context.paper.title, hit) for hit in state["hits"]]
    if context.selected:
        position = context.selected["position"]
        near = [p for p in passages if p["position"] <= position <= p["last_position"]]
        if not near:
            block = next(b for b in context.blocks if b.position == position)
            text = block.text or block.caption
            start = max(0, text.find(context.selected["quote"][:50]) - 500)
            near = [
                {
                    "kind": "paper",
                    "title": context.paper.title,
                    "paper_id": str(context.paper.id),
                    "arxiv_id": None,
                    "section": _section_of(context.blocks, position),
                    "page": block.page,
                    "position": position,
                    "last_position": position,
                    "text": text[start : start + 2000],
                }
            ]
            passages = passages[: FROM_PAPER - 1]
        passages = near + [p for p in passages if p not in near]
    return passages + state.get("outside", [])


def _source(kind: str, title: str, hit: Hit) -> dict:
    return {
        "kind": kind,
        "title": title,
        "paper_id": str(hit.paper_id),
        "arxiv_id": None,
        "section": hit.section,
        "page": hit.page,
        "position": hit.position,
        "last_position": hit.last_position,
        "text": hit.text,
    }


def _section_of(blocks: list[Block], position: int) -> str:
    section = ""
    for block in blocks:
        if block.position > position:
            break
        if block.kind == "heading":
            section = block.text[:200]
    return section


def _statement(answer: str, number: int) -> str:
    """The sentences that name this source."""
    parts = re.split(r"(?<=\])\s|\n+", answer)
    return " ".join(part for part in parts if f"[C{number}]" in part)


def _best_block(blocks: list[Block], passage: dict, statement: str) -> dict:
    """A passage can have several paragraphs. Point to the one that fits the statement."""

    def words(text: str) -> set[str]:
        return {
            word for word in re.findall(r"\w+", text.lower()) if len(word) > 3 or word.isdigit()
        }

    wanted = words(statement)
    inside = [
        block
        for block in blocks
        if passage["position"] <= block.position <= passage["last_position"]
        and (block.text or block.caption)
    ]
    if len(inside) < 2:
        return {}
    best = max(inside, key=lambda block: len(wanted & words(f"{block.caption} {block.text}")))
    quote = (best.text or best.caption)[:200]
    return {"position": best.position, "page": best.page, "quote": quote}


def _build():
    graph = StateGraph(State, context_schema=Context)
    for step in (search, rephrase, look_outside, write, check):
        graph.add_node(step.__name__, step)
    graph.add_edge(START, "search")
    graph.add_conditional_edges("search", after_search, ["rephrase", "look_outside", "write"])
    graph.add_edge("rephrase", "search")
    graph.add_edge("look_outside", "write")
    graph.add_edge("write", "check")
    graph.add_edge("check", END)
    return graph.compile()


FLOW = _build()
