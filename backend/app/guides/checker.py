"""Finds mistakes in code that an AI model wrote, by reading it. The code is never run."""

import ast
import io
import re
import tokenize
import warnings
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from pyflakes import checker as pyflakes
from pyflakes import messages

from app.chat.prompt import MARK, MARK_GROUP

MAX_CHARACTERS = 12_000
MAX_PROBLEMS = 8
MODULES = {
    "__future__",
    "collections",
    "copy",
    "dataclasses",
    "functools",
    "itertools",
    "math",
    "numpy",
    "random",
    "torch",
    "typing",
}
# An example for one part of a model needs none of these.
FORBIDDEN_CALLS = {"__import__", "breakpoint", "compile", "eval", "exec", "input", "open"}
FORBIDDEN_PARTS = {("torch", "hub"), ("torch", "load"), ("torch", "save"), ("np", "load")}
# Of the many messages of pyflakes, only the ones that mean that the code cannot work.
SERIOUS = (
    messages.DuplicateArgument,
    messages.ImportStarUsed,
    messages.ReturnOutsideFunction,
    messages.UndefinedLocal,
    messages.UndefinedName,
)
# What a class gets from "nn.Module".
MODULE_NAMES = set(
    "training parameters named_parameters buffers named_buffers modules named_modules children "
    "named_children train eval to cuda cpu half float double type apply forward zero_grad "
    "requires_grad_ register_buffer register_parameter register_module add_module state_dict "
    "load_state_dict get_parameter get_buffer get_submodule register_forward_hook extra_repr "
    "_modules _parameters _buffers __class__ __dict__ __name__ __doc__".split()
)
NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
UNIMPORTANT = {0.0, 1.0, 2.0}  # Positions and "two sub-layers": they prove nothing.
ASSUMPTION = re.compile(r"#\s*assumption\s*:?\s*(.+)", re.I)


@dataclass(frozen=True)
class CodeProblem:
    line: int
    text: str


def find_problems(code: str) -> list[CodeProblem]:
    if len(code) > MAX_CHARACTERS:
        return [CodeProblem(1, "The code is too long. Leave out everything that is not needed.")]
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(code)
    except SyntaxError as error:
        return [CodeProblem(error.lineno or 1, f"Syntax error: {error.msg}")]
    except (ValueError, RecursionError, MemoryError):
        return [CodeProblem(1, "This is not valid Python code.")]
    if not any(isinstance(n, ast.ClassDef | ast.FunctionDef) for n in tree.body):
        return [CodeProblem(1, "The code defines no class and no function.")]
    found = [
        *_find_unknown_names(tree),
        *_find_unwanted(tree),
        *(p for node in tree.body if isinstance(node, ast.ClassDef) for p in _check_class(node)),
    ]
    return sorted(dict.fromkeys(found), key=lambda problem: problem.line)[:MAX_PROBLEMS]


def _find_unknown_names(tree: ast.Module) -> Iterator[CodeProblem]:
    for message in pyflakes.Checker(tree).messages:
        if isinstance(message, SERIOUS):
            text = message.message % message.message_args
            yield CodeProblem(message.lineno, text[0].upper() + text[1:])


def _find_unwanted(tree: ast.Module) -> Iterator[CodeProblem]:
    for node in ast.walk(tree):
        match node:
            case ast.Compare(left=left, comparators=[right]) if ast.unparse(left) == ast.unparse(
                right
            ):
                text = f"'{ast.unparse(node)}' compares something with itself"
                yield CodeProblem(node.lineno, text)
                continue
            case ast.Import():
                names = [alias.name for alias in node.names]
            case ast.ImportFrom():
                names = [node.module or "." * node.level]
            case ast.Call(func=ast.Name(id=name)) if name in FORBIDDEN_CALLS:
                yield CodeProblem(node.lineno, f"{name}() is not allowed here")
                continue
            case ast.Attribute(value=ast.Name(id=first), attr=second) if (
                first,
                second,
            ) in FORBIDDEN_PARTS:
                yield CodeProblem(node.lineno, f"{first}.{second} is not allowed here")
                continue
            case _:
                continue
        for name in names:
            if name.split(".")[0] not in MODULES:
                yield CodeProblem(node.lineno, f"Only PyTorch and NumPy are allowed, not '{name}'")


def _check_class(node: ast.ClassDef) -> Iterator[CodeProblem]:
    """The usual mistakes in PyTorch modules, which one only sees when the code runs."""
    is_module = any(
        ast.unparse(base) in ("Module", "nn.Module", "torch.nn.Module") for base in node.bases
    )
    if node.bases and not is_module:
        return  # We do not know what it inherits.
    methods = {n.name: n for n in node.body if isinstance(n, ast.FunctionDef)}
    if is_module:
        if "forward" not in methods:
            yield CodeProblem(node.lineno, f"{node.name} has no forward() method")
        start = methods.get("__init__")
        if (
            start
            and "super()" not in ast.unparse(start)
            and "Module.__init__" not in ast.unparse(start)
        ):
            yield CodeProblem(start.lineno, f"{node.name} never calls super().__init__()")

    known = set(methods) | (MODULE_NAMES if is_module else {"__class__", "__dict__"})
    for item in node.body:
        targets = item.targets if isinstance(item, ast.Assign) else [getattr(item, "target", None)]
        known |= {target.id for target in targets if isinstance(target, ast.Name)}
    used: dict[str, int] = {}
    for inner in ast.walk(node):
        match inner:
            case ast.Attribute(value=ast.Name(id="self"), attr=name, ctx=ast.Load()):
                used.setdefault(name, inner.lineno)
            case ast.Attribute(value=ast.Name(id="self"), attr=name):
                known.add(name)
            # self.register_buffer("mask", ...) and setattr(self, "mask", ...)
            case ast.Call(func=ast.Attribute(value=ast.Name(id="self")), args=[first, *_]):
                known |= _text_of(first)
            case ast.Call(func=ast.Name(id="setattr"), args=[_, name, *_]):
                known |= _text_of(name)
    for name, line in used.items():
        if name not in known:
            yield CodeProblem(line, f"self.{name} is used, but {node.name} never sets it")


def _text_of(node: ast.AST) -> set[str]:
    is_text = isinstance(node, ast.Constant) and isinstance(node.value, str)
    return {node.value} if is_text else set()


# --- Comments that name a passage of the paper


def check_marks(code: str, passages: list[str]) -> tuple[str, list[int]]:
    """Keeps a mark like [C2] only if we sent this passage, and all numbers in its line are
    really there. Returns the numbers of the passages that are left."""
    known = [read_numbers(text) for text in passages]
    code = _without_marks_in_strings(code)
    lines = code.split("\n")
    used: set[int] = set()
    tokens = _read_tokens(code)
    for comment in tokens or []:
        if comment.type != tokenize.COMMENT or not MARK_GROUP.search(comment.string):
            continue
        row, column = comment.start
        named = {int(n) for m in MARK_GROUP.findall(comment.string) for n in re.findall(r"\d+", m)}
        text = re.sub(r"[ \t]+$", "", re.sub(r"\s*" + MARK_GROUP.pattern, "", comment.string))
        numbers = read_numbers(text)
        for token in tokens:
            if token.type == tokenize.NUMBER and token.start[0] == row:
                numbers |= read_numbers(token.string)
        valid = sorted(n for n in named if 1 <= n <= len(passages))
        if valid and numbers - UNIMPORTANT <= set().union(*(known[n - 1] for n in valid)):
            used |= set(valid)
            text += " " + "".join(f"[C{n}]" for n in valid)
        lines[row - 1] = (lines[row - 1][:column] + ("" if text == "#" else text)).rstrip()
    code = "\n".join(lines)
    if tokens is None:  # Broken code: we cannot tell comments from text, so trust no mark.
        code = MARK_GROUP.sub("", code)
    return code, sorted(used)


def _without_marks_in_strings(code: str) -> str:
    """The model also writes marks into the description of a class, where nothing checks them."""
    lines = code.split("\n")
    for token in reversed(_read_tokens(code) or []):
        if token.type != tokenize.STRING or not MARK_GROUP.search(token.string):
            continue
        (first, start), (last, end) = token.start, token.end
        text = re.sub(r"[ \t]*" + MARK_GROUP.pattern, "", token.string)
        whole = lines[first - 1][:start] + text + lines[last - 1][end:]
        lines[first - 1 : last] = whole.split("\n")
    return "\n".join(lines)


def find_assumptions(code: str) -> list[str]:
    """What the model had to choose itself, because the paper does not say it."""
    comments = [t.string for t in _read_tokens(code) or [] if t.type == tokenize.COMMENT]
    found = (ASSUMPTION.match(MARK.sub("", comment).strip()) for comment in comments)
    return list(dict.fromkeys(match[1].strip() for match in found if match))


def read_numbers(text: str) -> set[float]:
    return {float(number.replace(",", "")) for number in NUMBER.findall(text)}


def _read_tokens(code: str) -> list[tokenize.TokenInfo] | None:
    try:
        return list(tokenize.generate_tokens(io.StringIO(code).readline))
    except (tokenize.TokenError, SyntaxError, ValueError):
        return None


# --- Sizes of tensors


def calculate_sizes(symbols: Iterable[tuple[str, str]]) -> dict[str, int]:
    """The value of each symbol. A value can use the symbols before it, like "d_model // h"."""
    sizes: dict[str, int] = {}
    for name, value in symbols:
        size = calculate(value, sizes)
        if size is not None and name.isidentifier():
            sizes[name] = size
    return sizes


def calculate(text: str, sizes: dict[str, int]) -> int | None:
    """None if it uses an unknown symbol, or does not give a whole number above 0."""
    if len(text) > 60:
        return None
    try:
        size = _calculate(ast.parse(text.strip(), mode="eval").body, sizes)
    except (SyntaxError, ValueError, LookupError, ArithmeticError, RecursionError):
        return None
    return size if 0 < size < 10**9 else None


def _calculate(node: ast.AST, sizes: dict[str, int]) -> int:
    match node:
        case ast.Constant(value=int() as number) if not isinstance(number, bool):
            return number
        case ast.Name(id=name):
            return sizes[name]
        case ast.BinOp(left=left, op=op, right=right):
            a, b = _calculate(left, sizes), _calculate(right, sizes)
            match op:
                case ast.Add():
                    return a + b
                case ast.Sub():
                    return a - b
                case ast.Mult():
                    return a * b
                case ast.Div() | ast.FloorDiv() if a % b == 0:
                    return a // b
    raise ValueError("Not a size")
