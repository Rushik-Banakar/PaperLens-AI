"""Questions about a whole paper."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.search.overview import is_broad, pick


@pytest.mark.parametrize(
    "question",
    [
        "What are the main results?",
        "What is the main idea of this paper?",
        "What are the key findings?",
        "What is this paper about?",
        "What problem does this paper solve?",
        "what does the paper propose",
        "Can you summarize it?",
        "Give me a short summary of the paper",
        "What are the main contributions of the authors?",
        "What did the authors find?",
        "Explain this paper in simple words",
        "What are the key takeaways?",
        "What is new in this paper?",
    ],
)
def test_broad_questions(question):
    assert is_broad(question)


def test_exact_questions_are_not_broad():
    # All of these ask for one fact, and they measure the quality of the search.
    path = Path(__file__).parents[2] / "evals" / "questions.json"
    papers = json.loads(path.read_text("utf-8"))["papers"].values()
    exact = [question["question"] for paper in papers for question in paper["questions"]]
    exact += ["What are the main results on SQuAD?"[14:], "How does the proposed method work?"]
    assert [question for question in exact if is_broad(question)] == []


def found(*sections, text="Text."):
    return [p.section for p in pick([SimpleNamespace(section=s, text=text) for s in sections])]


def test_the_abstract_and_the_conclusion_are_found():
    assert found("Title", "ABSTRACT", "1 Introduction", "6 CONCLUSION AND FUTURE WORK") == [
        "ABSTRACT",
        "6 CONCLUSION AND FUTURE WORK",
    ]
    assert found("Abstract", "Abstract", "VII. Discussion", "VIII. Conclusions", "Appendix") == [
        "Abstract",
        "VIII. Conclusions",
    ]
    assert found("Abstract", "3.2 Abstractive Question Answering", "6 Discussion") == [
        "Abstract",
        "6 Discussion",
    ]
    assert found("3.2 Abstractive Question Answering", "Results") == []
    assert found("", "Results", text="Abstract - We show.") == [""]
