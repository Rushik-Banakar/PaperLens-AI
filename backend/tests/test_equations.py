"""The equation explorer, with a real database and a pretend AI service."""

import json

import httpx2
import pytest
from helpers import PICTURE, FakeParser, add_paper, allow_ai, block

from app.ai.gateway import repair_backslashes
from app.equations import prompt
from app.papers import worker
from app.search import indexer

PAPER = {
    "method": "structured",
    "blocks": [
        block("heading", "3.2 Attention", level=1),
        block(text="The keys K have dimension d_k. We use d_k = 64.", page=4),
        block("equation", "A = softmax( QKT √dk )V (1)", page=4, picture=PICTURE),
        block(text="Here Q are the queries.", page=4),
        block("equation", "y = x", page=5),
    ],
}
EXPLANATION = {
    "latex": r"$$A = \mathrm{softmax}\left(\frac{QK^T}{\sqrt{d_k}}\right)V \tag{1}$$",
    "unreadable": "",
    "summary": "It mixes the values with weights.",
    "simple": "Like a search in a library.",
    "intuition": "Dividing keeps the numbers small.",
    "symbols": [
        {"latex": "Q", "meaning": "Queries", "size": "n × d_k", "value": "", "source": 2},
        {"latex": "d_k", "meaning": "Size of a key", "size": "", "value": "64", "source": 1},
        {"latex": "V", "meaning": "Values", "size": None, "value": 512, "source": 1},
        {"latex": "K", "meaning": "Keys", "source": 99},
        {"latex": r"\lambda", "meaning": "Not in this equation", "source": 1},
    ],
    "steps": [{"title": "Compare:", "text": "Multiply $Q$ by $K^T$."}],
    "prerequisites": ["Softmax", "Dot product"],
}
DERIVATION = {
    "kind": "definition",
    "note": "The authors chose this form.",
    "assumptions": ["The numbers are independent."],
    "steps": [
        {"latex": r"q \cdot k = \sum_i q_i k_i", "reason": "Meaning of the product.", "source": 1},
        {"latex": "Var(q k) = d_k", "reason": "Sum of variances.", "source": None},
    ],
    "skipped": None,
}
EXAMPLE = {
    "about": "Two words look at each other.",
    "inputs": [
        {"name": "Q", "label": "Queries", "value": [[1, 0], [0, 1]]},
        {"name": "K", "label": "Keys", "value": [[1, 0], [1, 1]]},
    ],
    "steps": [
        {"name": "scores", "label": "Dot products", "formula": "Q @ transpose(K)", "value": 99},
        {"name": "half", "label": "", "formula": "scores / 2"},
    ],
}


@pytest.fixture
def paper_id(ada):
    allow_ai(ada)
    paper_id = add_paper(ada)
    worker.process_next(FakeParser(PAPER))
    indexer.index_next()
    return paper_id


def url(paper_id, position=2):
    return f"/api/v1/papers/{paper_id}/equations/{position}"


def write(browser, paper_id, part="explanation", position=2, **changes):
    return browser.post(url(paper_id, position), json={"part": part} | changes)


def test_explanation(ada, paper_id, ai):
    assert ada.get(url(paper_id)).json() == {"parts": []}
    ai.default = EXPLANATION
    response = write(ada, paper_id)
    assert response.status_code == 200, response.text
    content = response.json()["content"]
    assert content["latex"] == r"A = \mathrm{softmax}\left(\frac{QK^T}{\sqrt{d_k}}\right)V"
    assert content["from_picture"] is True
    symbols = {symbol["latex"]: symbol for symbol in content["symbols"]}
    assert list(symbols) == ["Q", "d_k", "V", "K"]
    assert symbols["Q"]["size"] == r"$n \times d_k$"
    assert symbols["Q"]["place"] == {"section": "3.2 Attention", "page": 4, "position": 3}
    assert symbols["d_k"]["value"] == "64"
    assert symbols["V"]["value"] == ""  # No passage says 512.
    assert symbols["K"]["place"] is None
    assert content["steps"] == [{"title": "Compare", "text": "Multiply $Q$ by $K^T$."}]

    assert write(ada, paper_id).json() == response.json()  # Saved.
    assert ada.get(url(paper_id)).json()["parts"] == [response.json()]
    assert len(ai.requests) == 1


def test_only_the_model_that_can_see_gets_the_picture(ada, paper_id, ai):
    ai.replies = [httpx2.Response(503), EXPLANATION]
    content = write(ada, paper_id).json()["content"]
    first, second = (request["messages"] for request in ai.requests)
    text, picture = first[1]["content"]
    assert picture["image_url"]["url"] == f"data:image/png;base64,{PICTURE['png']}"
    assert "trust the picture" in first[0]["content"]
    assert json.loads(text["text"])["raw_text"] == "A = softmax( QKT √dk )V (1)"
    assert "data:image" not in str(second)
    assert "picture shows" not in second[0]["content"]
    assert content["from_picture"] is False


def test_an_equation_without_a_picture(ada, paper_id, ai):
    ai.default = EXPLANATION | {"latex": "y = x", "symbols": []}
    assert write(ada, paper_id, position=4).json()["content"]["from_picture"] is False
    assert isinstance(ai.requests[0]["messages"][1]["content"], str)


def test_derivation(ada, paper_id, ai):
    assert write(ada, paper_id, "derivation").json()["code"] == "NOT_EXPLAINED"
    ai.replies = [EXPLANATION, DERIVATION]
    write(ada, paper_id)
    content = write(ada, paper_id, "derivation").json()["content"]
    assert content["kind"] == "definition"
    # Only the first step is from the paper.
    assert [step["place"] and step["place"]["page"] for step in content["steps"]] == [4, None]
    assert content["skipped"] == ""
    assert ai.sent()["equation"].startswith("A = ")


def test_example_is_calculated_by_us(ada, paper_id, ai):
    ai.replies = [EXPLANATION, EXAMPLE]
    write(ada, paper_id)
    steps = write(ada, paper_id, "example").json()["content"]["steps"]
    assert steps[0]["value"] == [[1, 1], [0, 1]]  # Not 99.
    assert steps[1] == {
        "name": "half",
        "label": "half",
        "formula": "scores / 2",
        "value": [[0.5, 0.5], [0, 0.5]],
    }

    def calculate(**inputs):
        return ada.post(url(paper_id) + "/calculate", json={"inputs": inputs})

    again = calculate(Q=[[2, 0], [0, 2]], K=[[1, 0], [1, 1]])
    assert again.json()[0]["value"] == [[2, 2], [0, 2]]
    assert len(ai.requests) == 2  # Without the AI.
    assert calculate(Q=[[2, 0], [0, 2]]).status_code == 422
    assert calculate(Q=[[2, 0]], K=[[1, 0], [1, 1]]).status_code == 422
    too_large = calculate(Q=[[1e9, 0], [0, 2]], K=[[1, 0], [1, 1]])
    assert too_large.json()["code"] == "CANNOT_CALCULATE"


def test_a_wrong_example_is_corrected_once(ada, paper_id, ai):
    bad = EXAMPLE | {"steps": [{"name": "a", "formula": "__import__('os') + Q + K"}]}
    ai.replies = [EXPLANATION, bad, EXAMPLE]
    write(ada, paper_id)
    assert write(ada, paper_id, "example").status_code == 200
    assert "not allowed" in ai.sent()["problem_to_correct"]

    unused = EXAMPLE | {"steps": EXAMPLE["steps"][1:]}
    ai.replies = [unused, bad]
    response = write(ada, paper_id, "example", replace=True)
    assert response.json()["code"] == "NO_EXAMPLE"
    # The old one is still there.
    assert [part["part"] for part in ada.get(url(paper_id)).json()["parts"]].count("example") == 1


def test_explaining_again_removes_the_other_parts(ada, paper_id, ai, monkeypatch):
    ai.replies = [EXPLANATION, EXAMPLE, EXPLANATION | {"summary": "Another text here."}]
    write(ada, paper_id)
    write(ada, paper_id, "example")
    monkeypatch.setattr(prompt, "VERSION", prompt.VERSION + 1)
    assert all(part["is_outdated"] for part in ada.get(url(paper_id)).json()["parts"])
    write(ada, paper_id, replace=True)
    (part,) = ada.get(url(paper_id)).json()["parts"]
    assert part["content"]["summary"] == "Another text here."
    assert part["is_outdated"] is False


def test_an_unreadable_equation(ada, paper_id, ai):
    ai.default = EXPLANATION | {"latex": "", "unreadable": "Everything."}
    assert write(ada, paper_id).json()["content"]["unreadable"] == "Everything."
    assert write(ada, paper_id, "example").json()["code"] == "UNREADABLE"


def test_who_may_ask(ada, paper_id, ai, new_user):
    ai.default = EXPLANATION
    write(ada, paper_id)
    bob = new_user("bob")
    allow_ai(bob)
    assert bob.get(url(paper_id)).status_code == 404
    assert write(bob, paper_id).status_code == 404
    calculate = bob.post(url(paper_id) + "/calculate", json={"inputs": {}})
    assert calculate.status_code == 404
    assert write(ada, paper_id, position=1).json()["code"] == "EQUATION_NOT_FOUND"
    assert write(ada, paper_id, "poem").status_code == 422
    allow_ai(ada, allowed=False)
    assert write(ada, paper_id).status_code == 200  # Already saved.
    assert write(ada, paper_id, position=4).status_code == 403
    assert len(ai.requests) == 1


def test_reading_the_paper_again_removes_everything(ada, paper_id, ai, owner_connection):
    ai.default = EXPLANATION
    write(ada, paper_id)
    owner_connection.execute("UPDATE papers SET status = 'queued', attempts = 0")
    worker.process_next(FakeParser(PAPER))
    assert ada.get(url(paper_id)).json() == {"parts": []}


def test_a_number_is_not_its_own_value():
    from app.concepts.passages import Passage
    from app.equations.service import _check_symbols

    answer = prompt.ExplanationAnswer(
        latex="y = 10000^d",
        summary="A long enough text.",
        symbols=[
            {"latex": "10000", "meaning": "Base", "value": "10000", "source": 1},
            {"latex": "d", "meaning": "Power", "value": "2", "source": 1},
        ],
    )
    passages = [Passage(1, 1, "", "We use 10000 and d = 2.")]
    assert [symbol.value for symbol in _check_symbols(answer, passages)] == ["", "2"]


def test_symbols_are_compared_without_styles():
    from app.equations.service import _check_symbols

    answer = prompt.ExplanationAnswer(
        latex=r"\mathbf{h}_t = W^{Q} x \cdot \text{lr}",
        summary="A long enough text.",
        symbols=[
            {"latex": r"h_{t}", "meaning": "State"},
            {"latex": r"\mathbf{W}^Q", "meaning": "Weights"},
            {"latex": "z", "meaning": "Nothing"},
        ],
    )
    assert [symbol.latex for symbol in _check_symbols(answer, [])] == [r"h_{t}", r"\mathbf{W}^Q"]


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        (r'"\frac{1}{2} \sqrt{x}"', r"\frac{1}{2} \sqrt{x}"),
        (r'"\\frac{1}{2} \\sqrt{x}"', r"\frac{1}{2} \sqrt{x}"),
        (r'"\beta \theta \rho \nabla \neq"', r"\beta \theta \rho \nabla \neq"),
        (r'"\underbrace{x} \\, \, \{"', r"\underbrace{x} \, \, \{"),
        (r'"One.\nTwo \"x\" \u00e9 a\\\\b"', 'One.\nTwo "x" é a\\\\b'),
    ],
)
def test_backslashes_in_json(written, expected):
    assert json.loads(repair_backslashes(written)) == expected
