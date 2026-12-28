"""The agent that writes the guide to one part of a paper, as a LangGraph graph.

    find -> plan -> (a detail is missing) -> look_up -> write -> check -> done
                 -> (nothing is missing)  ------------> write -> check -> (mistakes) -> fix -> check

It corrects its code at most twice. The check only reads the code and never runs it.
"""

import threading
from dataclasses import dataclass, field
from typing import TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from app.ai import gateway
from app.chat.prompt import READERS
from app.core.errors import AppError
from app.guides import checker, prompt
from app.guides.checker import CodeProblem
from app.papers.models import Paper
from app.search import service as search_service
from app.search.service import Hit

PASSAGES = 6
MORE_PASSAGES = 3  # For missing details.
MAX_CORRECTIONS = 2
# Only the better model may write guides: the second one invented formulas, and our check cannot
# see that. The free quota of one minute is often used up, so it is worth waiting this many seconds.
PATIENCE = 65
PATIENCE_TO_FIX = 30  # Online, everything together must end within 5 minutes.
TIMEOUT = 30
PLAN_TOKENS = 1800
CODE_TOKENS = 2200


class State(TypedDict, total=False):
    passages: list[Hit]
    plan: prompt.PlanAnswer
    code: str
    problems: list[CodeProblem]
    corrections: int
    gave_up: bool
    model: str


@dataclass
class Context:
    """What the steps need to know, but never change."""

    user_id: UUID
    level: str
    paper: Paper
    step: str
    about: str  # The sentence about this step in the roadmap.
    stop: threading.Event = field(default_factory=threading.Event)

    def go_on(self) -> None:
        if self.stop.is_set():
            raise Stopped


class Stopped(Exception):
    """The user has left the page."""


def find(state: State, runtime: Runtime[Context]) -> State:
    _report(runtime, "finding")
    context = runtime.context
    query = f"{context.step}. {context.about}".strip()
    hits = search_service.search(context.user_id, [context.paper.id], query, PASSAGES)
    return {
        "passages": sorted(hits, key=lambda hit: hit.position),
        "corrections": 0,
        "gave_up": False,
    }


def plan(state: State, runtime: Runtime[Context]) -> State:
    _report(runtime, "planning")
    context = runtime.context
    answer, model = gateway.ask(
        context.user_id,
        "code_plan",
        prompt.PLAN.format(reader=READERS[context.level]),
        prompt.plan_content(context.paper.title, context.step, state["passages"]),
        prompt.PlanAnswer,
        timeout=TIMEOUT,
        max_tokens=PLAN_TOKENS,
        patience=PATIENCE,
        best_only=True,
    )
    if not answer.found or not answer.overview.text:
        raise AppError(
            409, "NOT_IN_PAPER", f"This paper does not say enough about “{context.step}”."
        )
    return {"plan": answer, "model": model}


def after_plan(state: State) -> str:
    return "look_up" if any(state["plan"].missing) else "write"


def look_up(state: State, runtime: Runtime[Context]) -> State:
    """Search the paper again for details. New passages go to the end: the plan already names
    the others by their numbers."""
    _report(runtime, "looking_up")
    context, passages = runtime.context, list(state["passages"])
    for query in state["plan"].missing[:3]:
        hits = search_service.search(context.user_id, [context.paper.id], query, 2)
        new = [hit for hit in hits if hit.id not in {passage.id for passage in passages}]
        passages += new[:1]
    return {"passages": passages[: PASSAGES + MORE_PASSAGES]}


def write(state: State, runtime: Runtime[Context]) -> State:
    _report(runtime, "writing")
    context = runtime.context
    content = prompt.code_content(
        context.paper.title, context.step, state["plan"], state["passages"]
    )
    code, model = _write_code(runtime, prompt.CODE, content, PATIENCE)
    return {"code": code, "model": model}


def check(state: State, runtime: Runtime[Context]) -> State:
    _report(runtime, "checking")
    return {"problems": checker.find_problems(state["code"])}


def after_check(state: State) -> str:
    if not state["problems"] or state["gave_up"] or state["corrections"] == MAX_CORRECTIONS:
        return END
    return "fix"


def fix(state: State, runtime: Runtime[Context]) -> State:
    _report(runtime, "fixing")
    content = prompt.fix_content(state["code"], state["problems"])
    corrections = state["corrections"] + 1
    try:
        code, model = _write_code(runtime, prompt.FIX, content, PATIENCE_TO_FIX)
    except AppError:  # The first code with its known mistakes is better than nothing.
        return {"gave_up": True}
    # A correction can also make it worse.
    if len(checker.find_problems(code)) > len(state["problems"]):
        return {"corrections": corrections}
    return {"code": code, "model": model, "corrections": corrections}


def _report(runtime: Runtime[Context], stage: str) -> None:
    runtime.context.go_on()
    runtime.stream_writer({"type": "stage", "stage": stage})


def _write_code(
    runtime: Runtime[Context], instructions: str, content: str, patience: float
) -> tuple[str, str]:
    context, reader = runtime.context, prompt.CodeReader()

    def on_text(piece: str) -> bool:
        if text := reader.feed(piece):
            runtime.stream_writer({"type": "text", "text": text})
        return not context.stop.is_set() and not reader.is_complete

    model = gateway.write(
        context.user_id,
        "code",
        instructions,
        content,
        on_text,
        max_tokens=CODE_TOKENS,
        patience=patience,
        best_only=True,
    )
    context.go_on()
    return reader.code, model


def _build():
    graph = StateGraph(State, context_schema=Context)
    for step in (find, plan, look_up, write, check, fix):
        graph.add_node(step.__name__, step)
    graph.add_edge(START, "find")
    graph.add_edge("find", "plan")
    graph.add_conditional_edges("plan", after_plan, ["look_up", "write"])
    graph.add_edge("look_up", "write")
    graph.add_edge("write", "check")
    graph.add_conditional_edges("check", after_check, ["fix", END])
    graph.add_edge("fix", "check")
    return graph.compile()


FLOW = _build()
