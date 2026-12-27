"""The calculations of the quality report (evals/run.py). They need no AI and no database."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).parents[2]
sys.path.append(str(ROOT))

from evals import run  # noqa: E402

PAPERS = json.loads((ROOT / "evals/questions.json").read_text("utf-8"))["papers"]
QUESTIONS = [question for paper in PAPERS.values() for question in paper["questions"]]


def test_the_questions_are_complete():
    ids = [question["id"] for question in QUESTIONS]
    assert len(ids) == len(set(ids))
    assert {paper["split"] for paper in PAPERS.values()} == {"dev", "test"}
    # A question has both or none of them.
    assert all(("evidence" in q) == ("facts" in q) for q in QUESTIONS)
    without_answer = [q for q in QUESTIONS if "evidence" not in q]
    assert len(without_answer) / len(QUESTIONS) >= 0.2


@pytest.mark.parametrize(
    ("answer", "found", "correct"),
    [
        ("It uses 8 heads with 64 dimensions.", True, True),
        ("It uses eight heads with 64 dimensions.", True, True),
        ("It uses 8 heads.", True, False),
        ("8 and 64 are not in the paper.", False, False),
    ],
)
def test_a_correct_answer_has_all_facts(answer, found, correct):
    question = {"evidence": ["8 heads"], "facts": [["8", "eight"], ["64"]]}
    assert run.is_correct(question, {"answer": answer, "found": found}) is correct


def test_without_an_answer_in_the_paper_only_not_found_is_correct():
    assert run.is_correct({}, {"answer": "The paper does not say it.", "found": False})
    assert not run.is_correct({}, {"answer": "It is 5.", "found": True})


def test_the_place_of_the_evidence():
    question = {"evidence": ["warmup_steps = 4000"]}
    hits = [SimpleNamespace(text=text) for text in ("nothing", "with warmup_steps =\n4000.")]
    assert run.rank(question, hits) == 2
    assert run.rank(question, hits[:1]) is None


def test_an_answer_is_cut_into_statements():
    answer = "The model has two parts [C1]. Both parts are trained together.\n"
    answer += "- `A` starts with zeros [C2]"
    assert run.split_statements(answer) == [
        "The model has two parts [C1].",
        "Both parts are trained together.",
        "- `A` starts with zeros [C2]",
    ]


def test_shares():
    assert run.part(3, 4) == "3/4 = 75%"
    assert run.part(0, 0) == "not measured"
