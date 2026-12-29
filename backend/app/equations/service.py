"""Rules for the equation explorer. Each part is written when the user asks for it, and saved."""

import re
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from app.accounts.service import get_level
from app.ai import gateway
from app.chat.prompt import READERS
from app.concepts.passages import Passage
from app.core.errors import AppError
from app.equations import prompt
from app.equations.calculator import CalculationError, calculate
from app.equations.models import EquationPart
from app.equations.schemas import (
    CalculationStep,
    Derivation,
    DerivationStep,
    Example,
    ExampleInput,
    ExampleStep,
    Explanation,
    Number,
    PartName,
    Symbol,
)
from app.infrastructure.database import owner_session
from app.papers.models import NO_PAGE, Block, Paper
from app.papers.service import get_article, get_picture
from app.papers.web_version import latex_of
from app.search.context import as_json, find_context, find_sections, place_of

TIMEOUT = 30
PATIENCE = 45  # Seconds to wait for the model that can see, when its free quota is used up.
MAX_TOKENS = 2500  # An explanation is longer than other answers.
NEAR = 4  # Blocks before and after the equation. They usually explain its symbols.


def get_parts(user_id: UUID, paper_id: UUID, position: int) -> list[EquationPart]:
    _find_equation(user_id, paper_id, position)
    with owner_session(user_id) as db:
        return list(db.scalars(select(EquationPart).where(*_of(user_id, paper_id, position))))


def write(
    user_id: UUID, paper_id: UUID, position: int, part: PartName, replace: bool
) -> EquationPart:
    paper, blocks, equation = _find_equation(user_id, paper_id, position)
    before = _find_saved(user_id, paper_id, position, part)
    if before and not replace:
        return before
    busy = "Another equation is still being explained."
    with gateway.one_at_a_time(user_id, "equation", busy):
        # Perhaps the same part was written while this request was waiting.
        saved = _find_saved(user_id, paper_id, position, part)
        if saved and (not replace or before is None or saved.created_at != before.created_at):
            return saved
        gateway.check_allowed(user_id)
        query = f"{find_sections(blocks)[position]}: where {equation.text[:300]}"
        passages = find_context(user_id, paper, blocks, equation, query, NEAR)
        if part == "explanation":
            content, model = _explain(user_id, paper, equation, passages)
        else:
            latex = _get_latex(user_id, paper_id, position)
            make = _derive if part == "derivation" else _make_example
            content, model = make(user_id, paper, latex, passages)
        return _save(user_id, paper_id, position, part, content.model_dump(), model)


def recalculate(
    user_id: UUID, paper_id: UUID, position: int, inputs: dict[str, Number]
) -> list[ExampleStep]:
    """The saved example with other numbers. This does not use the AI model."""
    saved = _find_saved(user_id, paper_id, position, "example")
    if saved is None:
        raise AppError(404, "EXAMPLE_NOT_FOUND", "This example does not exist. Reload the page.")
    example = Example.model_validate(saved.content)
    shapes = {item.name: _shape(item.value) for item in example.inputs}
    if {name: _shape(value) for name, value in inputs.items()} != shapes:
        raise AppError(422, "WRONG_INPUTS", "Please fill in every number.")
    try:
        return _run(inputs, example.steps)
    except CalculationError as error:
        raise AppError(422, "CANNOT_CALCULATE", str(error)) from None


# --- The three parts


def _explain(
    user_id: UUID, paper: Paper, equation: Block, passages: list[Passage]
) -> tuple[Explanation, str]:
    try:
        picture = get_picture(user_id, paper.id, equation.position)
    except AppError:
        picture = None
    reader = READERS[get_level(user_id)]
    content = as_json(paper.title, passages, raw_text=equation.text[:2000])

    is_exact = equation.page == NO_PAGE
    source = prompt.FROM_LATEX if is_exact else prompt.FROM_TEXT

    answer, model = gateway.ask(
        user_id,
        "equation",
        prompt.explain_instructions(reader, source),
        content,
        prompt.ExplanationAnswer,
        timeout=TIMEOUT,
        max_tokens=MAX_TOKENS,
        picture=picture
        and gateway.Picture(
            picture, prompt.explain_instructions(reader, prompt.FROM_PICTURE), PATIENCE
        ),
    )
    explanation = Explanation(
        latex=latex_of(equation.text) if is_exact else answer.latex,
        unreadable="" if is_exact else answer.unreadable,
        from_picture=picture is not None and gateway.can_see(model),
        summary=answer.summary,
        simple=answer.simple,
        intuition=answer.intuition,
        symbols=_check_symbols(answer, passages),
        steps=[
            CalculationStep(title=step.title.rstrip(":"), text=step.text)
            for step in answer.steps[:8]
        ],
        prerequisites=[name for name in answer.prerequisites if name][:5],
    )
    return explanation, model


def _derive(
    user_id: UUID, paper: Paper, latex: str, passages: list[Passage]
) -> tuple[Derivation, str]:
    answer, model = gateway.ask(
        user_id,
        "derivation",
        prompt.DERIVE.format(reader=READERS[get_level(user_id)]),
        as_json(paper.title, passages, equation=latex),
        prompt.DerivationAnswer,
        timeout=TIMEOUT,
        max_tokens=MAX_TOKENS,
    )
    steps = [
        DerivationStep(latex=step.latex, reason=step.reason, place=place_of(step.source, passages))
        for step in answer.steps[:8]
        if step.latex
    ]
    if not steps and not answer.note:
        raise _nothing_written()
    derivation = Derivation(
        kind=answer.kind,
        note=answer.note,
        assumptions=[text for text in answer.assumptions if text][:6],
        steps=steps,
        skipped=answer.skipped,
    )
    return derivation, model


def _make_example(
    user_id: UUID, paper: Paper, latex: str, passages: list[Passage]
) -> tuple[Example, str]:
    """If the calculator cannot run the example, the model may correct it once."""
    problem: dict = {}
    for _ in range(2):
        answer, model = gateway.ask(
            user_id,
            "example",
            prompt.EXAMPLE.format(reader=READERS[get_level(user_id)]),
            as_json(paper.title, passages, equation=latex, **problem),
            prompt.ExampleAnswer,
            timeout=TIMEOUT,
            max_tokens=MAX_TOKENS,
        )
        try:
            return _check_example(answer), model
        except CalculationError as error:
            problem = {
                "your_last_answer": answer.model_dump(),
                "problem_to_correct": str(error),
            }
    raise AppError(
        503,
        "NO_EXAMPLE",
        "The AI could not make an example that our calculator can check. You can try again.",
    )


def _check_example(answer: prompt.ExampleAnswer) -> Example:
    names = [item.name for item in answer.inputs]
    if len(set(names)) != len(names):
        raise CalculationError("Every input needs its own name.")
    formulas = " ".join(step.formula for step in answer.steps)
    for name in names:
        if not re.search(rf"\b{re.escape(name)}\b", formulas):
            raise CalculationError(f'The input "{name[:40]}" is never used.')
    steps = _run({item.name: item.value for item in answer.inputs}, answer.steps)
    return Example(
        about=answer.about,
        inputs=[
            ExampleInput(name=item.name, label=item.label, value=item.value)
            for item in answer.inputs
        ],
        steps=steps,
    )


def _run(
    inputs: dict[str, Number], steps: list[prompt.ExampleStepAnswer] | list[ExampleStep]
) -> list[ExampleStep]:
    values = calculate(inputs, [(step.name, step.formula) for step in steps])
    return [
        ExampleStep(
            name=step.name, label=step.label or step.name, formula=step.formula, value=value
        )
        for step, value in zip(steps, values, strict=True)
    ]


def _check_symbols(answer: prompt.ExplanationAnswer, passages: list[Passage]) -> list[Symbol]:
    """Only symbols that are in the equation, and only values that are in the paper."""
    equation = _letters(answer.latex)
    symbols: dict[str, Symbol] = {}
    for item in answer.symbols[:20]:
        key = _letters(item.latex)
        if not key or not item.meaning or (equation and key not in equation):
            continue
        place = place_of(item.source, passages)
        text = passages[item.source - 1].text if place else ""
        numbers = re.findall(r"\d+(?:\.\d+)?", item.value)
        is_new = item.value != item.latex  # Not "10000 = 10000".
        is_known = (
            place and is_new and numbers and all(re.search(rf"\b{n}\b", text) for n in numbers)
        )
        symbols.setdefault(
            key,
            Symbol(
                latex=item.latex,
                meaning=item.meaning,
                size=_as_math(item.size),
                value=item.value.replace("$", "") if is_known else "",
                place=place,
            ),
        )
    return list(symbols.values())


def _as_math(size: str) -> str:
    """Models write "n × d_k" in different ways. Our texts have formulas between $ signs."""
    if "$" in size or not re.search(r"[\\_^×]", size):
        return size
    return "$" + size.replace("×", r"\times") + "$"


def _letters(latex: str) -> str:
    r"""To compare notations: "\mathbf{W}^{Q}" and "W^Q" are the same symbol."""
    latex = re.sub(
        r"\\(?:mathrm|mathbf|mathit|mathbb|text|operatorname|boldsymbol|bm)\b", "", latex
    )
    latex = re.sub(
        r"\\(?:left|right|big|Big|quad|qquad|limits|displaystyle)\b|\\[,;:! ]", "", latex
    )
    return re.sub(r"[\s{}\\*]", "", latex)


# --- Saving


def _find_equation(
    user_id: UUID, paper_id: UUID, position: int
) -> tuple[Paper, list[Block], Block]:
    paper, rows = get_article(user_id, paper_id)
    blocks = [row[0] for row in rows]
    equation = next((b for b in blocks if b.position == position and b.kind == "equation"), None)
    if equation is None:
        raise AppError(404, "EQUATION_NOT_FOUND", "This equation does not exist. Reload the page.")
    return paper, blocks, equation


def _get_latex(user_id: UUID, paper_id: UUID, position: int) -> str:
    explanation = _find_saved(user_id, paper_id, position, "explanation")
    if explanation is None:
        raise AppError(409, "NOT_EXPLAINED", "Let the AI explain this equation first.")
    if not explanation.content["latex"]:
        raise AppError(
            422, "UNREADABLE", "The AI could not read this equation, so it cannot do this."
        )
    return explanation.content["latex"]


def _of(user_id: UUID, paper_id: UUID, position: int) -> list:
    return [
        EquationPart.owner_id == user_id,
        EquationPart.paper_id == paper_id,
        EquationPart.position == position,
    ]


def _find_saved(
    user_id: UUID, paper_id: UUID, position: int, part: PartName
) -> EquationPart | None:
    with owner_session(user_id) as db:
        return db.scalar(
            select(EquationPart).where(*_of(user_id, paper_id, position), EquationPart.part == part)
        )


def _save(
    user_id: UUID, paper_id: UUID, position: int, part: PartName, content: dict, model: str
) -> EquationPart:
    """The old text is only replaced now, when the new one is complete."""
    values = {
        "content": content,
        "model": model,
        "version": prompt.VERSION,
        "created_at": func.clock_timestamp(),
    }
    key = {"owner_id": user_id, "paper_id": paper_id, "position": position, "part": part}
    try:
        with owner_session(user_id) as db:
            if part == "explanation":  # The others were made from the old reading.
                db.execute(delete(EquationPart).where(*_of(user_id, paper_id, position)))
            query = (
                insert(EquationPart)
                .values(id=uuid4(), **key, **values)
                .on_conflict_do_update(constraint="uq_equation_parts", set_=values)
                .returning(EquationPart)
            )
            return db.scalars(query).one()
    except IntegrityError:  # The paper was deleted in the meantime.
        raise AppError(
            404, "PAPER_NOT_FOUND", "This paper does not exist or was deleted."
        ) from None


def _shape(value: Number) -> tuple:
    if not isinstance(value, list):
        return ()
    return (len(value), *{_shape(item) for item in value})


def _nothing_written() -> AppError:
    return AppError(503, "NOTHING_WRITTEN", "The AI did not find enough to write. Try again.")
