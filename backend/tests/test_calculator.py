"""The calculator for worked examples. Its formulas come from an AI model, so nothing is trusted."""

import time

import numpy as np
import pytest

from app.equations.calculator import CalculationError, calculate


def result(formula, **inputs):
    return calculate(inputs, [("result", formula)])[0]


def test_attention():
    inputs = {"Q": [[1, 0], [0, 1]], "K": [[1, 0], [1, 1]], "V": [[1, 2], [3, 4]]}
    steps = [
        ("scores", "Q @ transpose(K)"),
        ("scaled", "scores / sqrt(columns(K))"),
        ("weights", "softmax(scaled)"),
        ("output", "weights @ V"),
    ]
    values = calculate(inputs, steps)
    assert values[0] == [[1, 1], [0, 1]]
    assert values[2][0] == [0.5, 0.5]
    assert values[3][1] == pytest.approx([2.3395, 3.3395], abs=1e-4)
    assert calculate(inputs, steps) == values


@pytest.mark.parametrize(
    ("formula", "expected"),
    [
        ("-x ** 2 + 1", -8),
        ("2 * pi", 6.283185307179586),
        ("max(0, 1 - x)", 0),
        ("sum(m, 1)", [3, 7]),
        ("sum(m, 0)", [4, 6]),
        ("mean(m)", 2.5),
        ("max(m)", 4),
        ("m * m", [[1, 4], [9, 16]]),
        ("m @ identity(2)", [[1, 2], [3, 4]]),
        ("concat(m, m)", [[1, 2, 1, 2], [3, 4, 3, 4]]),
        ("norm(v)", 5),
        ("v @ v", 25),
    ],
)
def test_formulas(formula, expected):
    value = result(formula, x=3, m=[[1, 2], [3, 4]], v=[3, 4])
    assert np.array(value) == pytest.approx(np.array(expected))


@pytest.mark.parametrize(
    "formula",
    [
        "__import__('os').system('dir')",
        "eval('1')",
        "exec('x = 1')",
        "open('/etc/passwd')",
        "x.__class__",
        "x.__class__.__bases__[0].__subclasses__()",
        "().__class__",
        "sqrt.run",
        "sqrt",
        "m[0]",
        "[y for y in m]",
        "(lambda: 1)()",
        "x if x else 1",
        "x > 1",
        "x and 1",
        "x // 2",
        "x << 1000",
        "~x",
        "sqrt(x=1)",
        "sqrt(*m)",
        "sqrt(1, 2)",
        "f'{x}'",
        "'text'",
        "True",
        "None",
        "1j",
        "(y := 1)",
        "x; x",
        "import os",
        "unknown + 1",
        "",
    ],
)
def test_anything_else_is_refused(formula):
    with pytest.raises(CalculationError):
        result(formula, x=3, m=[[1, 2], [3, 4]])


@pytest.mark.parametrize(
    "formula",
    [
        "1 / 0",
        "log(0)",
        "sqrt(0 - 1)",
        "9 ** 9 ** 9 ** 9",
        "exp(exp(x))",
        "1" + "0" * 190 + " * x ** 300",
        "m @ v",
        "m + v",
        "softmax(x)",
        "identity(1000000)",
        "identity(1.5)",
        "concat(m, concat(m, concat(m, m)))",
        "sum(m, 7)",
        "columns(x)",
        "(" * 99 + "x" + ")" * 99,
        "-" * 199 + "x",
        "x + " * 100 + "x",
    ],
)
def test_impossible_or_too_large(formula):
    start = time.perf_counter()
    # Many brackets or signs are harmless, so these may also work.
    try:
        assert isinstance(result(formula, x=9, m=[[1, 2], [3, 4]], v=[1, 2, 3]), float)
        assert formula[0] in "(-"
    except CalculationError as error:
        assert str(error)
    assert time.perf_counter() - start < 1


@pytest.mark.parametrize(
    "value", [[[1, 2], [3]], [], [[]], float("nan"), float("inf"), 1e9, [0] * 7, [[[1]]], "x", None]
)
def test_bad_inputs(value):
    with pytest.raises(CalculationError):
        result("x", x=value)


def test_names_and_limits():
    for name in ("sqrt", "1a", "a b", "__class__", ""):
        with pytest.raises(CalculationError):
            calculate({name: 1}, [("result", "1")])
    with pytest.raises(CalculationError):  # An input cannot be replaced.
        calculate({"x": 1}, [("x", "2")])
    with pytest.raises(CalculationError):
        calculate({}, [])
    with pytest.raises(CalculationError):
        calculate({}, [(f"s{i}", "1") for i in range(9)])
