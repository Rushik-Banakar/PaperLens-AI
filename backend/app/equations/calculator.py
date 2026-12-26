"""A small calculator for formulas like "softmax(Q @ transpose(K) / sqrt(d_k))".

The formulas come from an AI model, so they must never run as Python code. Python's own
parser only turns the text into a tree. We then walk through that tree ourselves, and every
part that is not listed here is an error: there are no attributes, no imports, no indexing
and no functions except the ones below. Everything is small, so it always finishes at once.
"""

import ast
import math
import operator
import re
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

MAX_SIDE = 6  # Rows or columns.
MAX_FORMULA = 200  # Characters.
MAX_STEPS = 8
MAX_INPUTS = 6
MAX_NUMBER = 1e6  # For inputs.
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,30}")

Value = float | list[float] | list[list[float]]


class CalculationError(ValueError):
    """The formula cannot be calculated. The message is written for the user."""


@dataclass(frozen=True)
class Function:
    run: Callable
    arguments: tuple[int, ...]  # How many it can have.


def _softmax(x):
    if x.ndim == 0:
        raise CalculationError("softmax needs several numbers.")
    powers = np.exp(x - x.max(axis=-1, keepdims=True))
    return powers / powers.sum(axis=-1, keepdims=True)


def _along(function: Callable) -> Callable:
    """Of all numbers, or with a second argument: 0 for each column, 1 for each row."""

    def run(x, axis=None):
        if axis is None:
            return function(x)
        if axis.ndim or float(axis) not in (0, 1) or int(axis) >= x.ndim:
            raise CalculationError("The direction must be 0 (columns) or 1 (rows).")
        return function(x, axis=int(axis))

    return run


def _largest(function: Callable, pairwise: Callable) -> Callable:
    return lambda x, y=None: function(x) if y is None else pairwise(x, y)


def _columns(x):
    if x.ndim == 0:
        raise CalculationError("A single number has no columns.")
    return np.float64(x.shape[-1])


def _identity(n):
    if n.ndim or not 1 <= float(n) <= MAX_SIDE or float(n) % 1:
        raise CalculationError(f"identity needs a whole number from 1 to {MAX_SIDE}.")
    return np.eye(int(n))


FUNCTIONS = {
    "sqrt": Function(np.sqrt, (1,)),
    "exp": Function(np.exp, (1,)),
    "log": Function(np.log, (1,)),
    "log2": Function(np.log2, (1,)),
    "abs": Function(np.abs, (1,)),
    "sin": Function(np.sin, (1,)),
    "cos": Function(np.cos, (1,)),
    "tanh": Function(np.tanh, (1,)),
    "relu": Function(lambda x: np.maximum(x, 0.0), (1,)),
    "sigmoid": Function(lambda x: 1 / (1 + np.exp(-x)), (1,)),
    "softmax": Function(_softmax, (1,)),
    "transpose": Function(np.transpose, (1,)),
    "norm": Function(lambda x: np.sqrt((x * x).sum()), (1,)),
    "columns": Function(_columns, (1,)),
    "identity": Function(_identity, (1,)),
    "sum": Function(_along(np.sum), (1, 2)),
    "mean": Function(_along(np.mean), (1, 2)),
    "max": Function(_largest(np.max, np.maximum), (1, 2)),
    "min": Function(_largest(np.min, np.minimum), (1, 2)),
    "concat": Function(lambda x, y: np.concatenate([x, y], axis=-1), (2,)),
}
CONSTANTS = {"pi": math.pi, "e": math.e}
OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.MatMult: operator.matmul,
}


def calculate(inputs: dict[str, Value], steps: list[tuple[str, str]]) -> list[Value]:
    """Calculate the steps, given as (name, formula). Later steps can use earlier ones."""
    if not 1 <= len(steps) <= MAX_STEPS or len(inputs) > MAX_INPUTS:
        raise CalculationError("This example has too many or too few parts.")
    known: dict[str, np.ndarray] = {}
    for name, value in inputs.items():
        _add(known, name, _to_array(name, value))
    results = []
    for name, formula in steps:
        _add(known, name, _evaluate(formula, known))
        results.append(known[name].tolist())
    return results


def _add(known: dict[str, np.ndarray], name: str, value: np.ndarray) -> None:
    if not NAME.fullmatch(name) or name in FUNCTIONS or name in known:
        raise CalculationError(f'"{name[:40]}" cannot be used as a name here.')
    known[name] = value


def _to_array(name: str, value: Value) -> np.ndarray:
    try:
        array = np.array(value, dtype=np.float64)
    except (TypeError, ValueError, OverflowError):  # Such as rows with different lengths.
        raise CalculationError(f"{name} is not a number, a list or a table.") from None
    if array.size == 0 or not np.all(np.abs(array) <= MAX_NUMBER):  # Also finds "nan".
        raise CalculationError(f"{name} has a number that is missing or too large.")
    return _check_size(array)


def _check_size(array: np.ndarray) -> np.ndarray:
    if array.ndim > 2 or any(side > MAX_SIDE for side in array.shape):
        raise CalculationError(f"Tables can have at most {MAX_SIDE} rows and columns.")
    return array


def _evaluate(formula: str, known: dict[str, np.ndarray]) -> np.ndarray:
    if len(formula) > MAX_FORMULA:
        raise CalculationError("This formula is too long.")
    try:
        tree = ast.parse(formula.strip(), mode="eval")
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        raise CalculationError(f'"{formula[:60]}" is not a formula.') from None
    try:
        # Unclear results, such as a division by zero, become errors instead of "inf".
        with np.errstate(divide="raise", over="raise", invalid="raise", under="ignore"):
            result = _check_size(np.asarray(_visit(tree.body, known), dtype=np.float64))
    except CalculationError:
        raise
    except FloatingPointError:
        raise CalculationError("These numbers lead to a division by zero or no result.") from None
    except (ValueError, TypeError, OverflowError, RecursionError):
        raise CalculationError(f'The sizes do not fit together in "{formula[:60]}".') from None
    if not np.all(np.isfinite(result)):
        raise CalculationError("These numbers lead to a result that is too large.")
    return result


def _visit(node: ast.expr, known: dict[str, np.ndarray]) -> np.ndarray:
    match node:
        case ast.Constant(value=int() | float() as number) if not isinstance(number, bool):
            return np.asarray(float(number))
        case ast.Name(id=name) if name in known:
            return known[name]
        case ast.Name(id=name) if name in CONSTANTS:
            return np.asarray(CONSTANTS[name])
        case ast.Name(id=name):
            raise CalculationError(f'"{name[:40]}" has no value.')
        case ast.UnaryOp(op=ast.USub() | ast.UAdd() as sign, operand=operand):
            value = _visit(operand, known)
            return -value if isinstance(sign, ast.USub) else value
        case ast.BinOp(left=left, op=op, right=right) if type(op) in OPERATORS:
            result = OPERATORS[type(op)](_visit(left, known), _visit(right, known))
            return _check_size(np.asarray(result))
        case ast.Call(func=ast.Name(id=name), args=arguments, keywords=[]) if name in FUNCTIONS:
            function = FUNCTIONS[name]
            if len(arguments) not in function.arguments:
                raise CalculationError(f"{name} got the wrong number of values.")
            values = [_visit(argument, known) for argument in arguments]
            return _check_size(np.asarray(function.run(*values)))
    raise CalculationError(f'"{ast.unparse(node)[:60]}" is not allowed in a formula.')
