"""Comparisons of papers, with a real database and a pretend AI service."""

import httpx2
import pytest
from helpers import PDF, FakeParser, add_paper, allow_ai, block

from app.comparisons import prompt, service
from app.papers import worker
from app.search import indexer

CATS = [
    block("title", "CatNet: Counting cats"),
    block("heading", "1 Method", level=1),
    block(text="CatNet uses attention to count cats."),
    block("heading", "2 Results", level=1),
    block(text="It reaches 28.4 BLEU on WMT 2014.", page=3),
]
DOGS = [
    block("title", "DogNet: Counting dogs"),
    block("heading", "1 Method", level=1),
    block(text="DogNet uses attention to count dogs."),
    block("heading", "2 Results", level=1),
    block(text="It reaches 25.1 BLEU on WMT 2014 and 90 F1 on SQuAD.", page=4),
]
CAT_FACTS = {
    "approach": {"method": {"text": "It uses attention.", "sources": [1]}},
    "outcome": {"results": {"text": "It reaches 28.4 BLEU on WMT 2014.", "sources": [2]}},
}
DOG_FACTS = {
    "approach": {"method": {"text": "It uses attention.", "sources": [1]}},
    "outcome": {
        "results": {"text": "It reaches 25.1 BLEU on WMT 2014 and 90 F1 on SQuAD.", "sources": [2]}
    },
}
# The facts are: 1 problem and 2 method and 3 results of P1, then the same as 4, 5, 6 for P2.
GOOD = {
    "similarities": [
        {
            "title": "Attention",
            "evidence": [
                {"fact": 2, "quote": "uses attention"},
                {"fact": 5, "quote": "Attention."},
            ],
            "text": "P1 and P2 use attention.",
        },
        {
            "title": "Invented quote",
            "evidence": [
                {"fact": 2, "quote": "uses attention"},
                {"fact": 5, "quote": "has a decoder"},
            ],
            "text": "P1 and P2 have a decoder.",
        },
    ],
    "differences": [{"title": "Data", "text": "Only P2 was tested on SQuAD.", "facts": ["F3", 6]}],
    "conflicts": [],
    "measurements": [
        {"fact": 3, "dataset": "WMT 2014", "metric": "BLEU", "value": 28.4},
        {"fact": 6, "dataset": "SQuAD", "metric": "F1", "value": "90"},
        {"fact": 6, "dataset": "WMT-2014", "metric": "bleu", "value": "25.1"},
        {"fact": 6, "dataset": "WMT 2014", "metric": "BLEU", "value": "99"},
        {"fact": 6, "dataset": "ImageNet", "metric": "F1", "value": "90"},
    ],
    "conclusion": {"text": "P1 is about cats. P2 has 77 dogs.", "facts": [1, 4]},
}


def add(browser, blocks, name):
    paper_id = add_paper(browser, PDF + name.encode())
    worker.process_next(FakeParser({"method": "structured", "blocks": blocks}))
    indexer.index_next()
    return paper_id


@pytest.fixture
def papers(ada):
    allow_ai(ada)
    return [add(ada, CATS, "cats"), add(ada, DOGS, "dogs")]


def summarize(browser, ai, paper_id, facts):
    first = {"problem": {"text": "Animals must be counted.", "sources": [1]}}
    for part, reply in ({"problem": first} | facts).items():
        ai.default = reply
        response = browser.post(f"/api/v1/papers/{paper_id}/summary", json={"part": part})
        assert response.status_code == 200, response.text


def start(browser, papers):
    return browser.post("/api/v1/comparisons", json={"paper_ids": papers})


def write(browser, comparison, **changes):
    return browser.post(f"/api/v1/comparisons/{comparison}/analysis", json=changes)


def ask(browser, comparison, question="Who uses attention?"):
    return browser.post(f"/api/v1/comparisons/{comparison}/questions", json={"question": question})


@pytest.fixture
def ready(ada, papers, ai):
    """A comparison of two papers that already have their summaries."""
    summarize(ada, ai, papers[0], CAT_FACTS)
    summarize(ada, ai, papers[1], DOG_FACTS)
    ai.requests.clear()
    return start(ada, papers).json()["id"]


def test_starting_does_not_ask_the_ai(ada, papers, ai):
    response = start(ada, papers)
    assert response.status_code == 200, response.text
    comparison = response.json()
    assert [p["name"] for p in comparison["papers"]] == ["CatNet", "DogNet"]
    assert comparison["papers"][0]["missing_parts"] == ["problem", "approach", "outcome"]
    assert comparison["analysis"] is None
    assert write(ada, comparison["id"]).json()["code"] == "SUMMARY_MISSING"
    assert ai.requests == []

    # The same papers in another order are the same comparison.
    assert start(ada, papers[::-1]).json()["id"] == comparison["id"]
    listed = ada.get("/api/v1/comparisons").json()["items"]
    assert [c["id"] for c in listed] == [comparison["id"]]
    assert listed[0]["is_written"] is False
    assert [p["title"] for p in listed[0]["papers"]] == [
        "CatNet: Counting cats",
        "DogNet: Counting dogs",
    ]


def test_choosing_papers(ada, new_user, papers):
    assert start(ada, papers[:1]).status_code == 422
    assert start(ada, [papers[0]] * 2).status_code == 422
    assert start(ada, papers * 3).status_code == 422
    waiting = add_paper(ada, PDF + b"waiting")
    assert start(ada, [papers[0], waiting]).json()["code"] == "PAPER_NOT_READY"
    bob = new_user("bob")
    assert start(bob, papers).json()["code"] == "PAPER_NOT_FOUND"


def test_the_answer_is_checked_and_saved(ada, ready, ai):
    ai.default = GOOD
    response = write(ada, ready)
    assert response.status_code == 200, response.text
    comparison = response.json()
    content = comparison["analysis"]["content"]
    assert comparison["analysis"]["is_outdated"] is False
    assert content["similarities"] == [
        {
            "title": "Attention",
            "text": "CatNet and DogNet use attention.",
            "places": [
                {"paper": 1, "section": "1 Method", "page": 1, "position": 2},
                {"paper": 2, "section": "1 Method", "page": 1, "position": 2},
            ],
        }
    ]
    assert content["differences"][0]["text"] == "Only DogNet was tested on SQuAD."
    # The sentence with the invented number 77 is gone.
    assert content["conclusion"]["text"] == "CatNet is about cats."
    # The same dataset and metric come together. Invented values and datasets are left out.
    assert content["benchmarks"] == [
        {
            "dataset": "WMT 2014",
            "metric": "BLEU",
            "results": [{"paper": 1, "value": "28.4"}, {"paper": 2, "value": "25.1"}],
        },
        {"dataset": "SQuAD", "metric": "F1", "results": [{"paper": 2, "value": "90"}]},
    ]
    sent = ai.sent()
    assert [p["title"] for p in sent["papers"]] == [
        "CatNet: Counting cats",
        "DogNet: Counting dogs",
    ]
    assert [f["paper"] for f in sent["facts"]] == ["P1"] * 3 + ["P2"] * 3

    assert write(ada, ready).json() == comparison
    assert ada.get(f"/api/v1/comparisons/{ready}").json() == comparison
    assert len(ai.requests) == 1


def test_statements_need_facts_about_every_paper(ada, ready, ai):
    bad = [
        {"title": "One paper", "text": "P1 uses attention.", "facts": [2, 3]},
        {"title": "No facts", "text": "P1 and P2 are good.", "facts": []},
        {"title": "Unknown", "text": "P1 and P3 use attention.", "facts": [2, 5]},
        {"title": "Wrong numbers", "text": "P1 and P2 use attention.", "facts": [2, 99]},
    ]
    ai.default = {"similarities": bad, "differences": bad}
    assert write(ada, ready).json()["code"] == "NOTHING_WRITTEN"
    ai.default = GOOD | {"conflicts": bad}
    assert write(ada, ready).json()["analysis"]["content"]["conflicts"] == []


def test_writing_again(ada, papers, ready, ai):
    ai.default = GOOD
    old = write(ada, ready).json()
    ai.replies = [httpx2.Response(500), httpx2.Response(500)]
    assert write(ada, ready, replace=True).json()["code"] == "AI_UNAVAILABLE"
    assert ada.get(f"/api/v1/comparisons/{ready}").json() == old

    ai.default = CAT_FACTS["outcome"]
    again = {"part": "outcome", "replace": True}
    assert ada.post(f"/api/v1/papers/{papers[0]}/summary", json=again).status_code == 200
    comparison = ada.get(f"/api/v1/comparisons/{ready}").json()
    assert comparison["analysis"]["is_outdated"] is True
    ai.default = GOOD
    assert write(ada, ready, replace=True).json()["analysis"]["is_outdated"] is False


def test_a_question_searches_each_paper_alone(ada, ready, ai, monkeypatch):
    other = [
        block("title", "Private"),
        block("heading", "1 Method", level=1),
        block(text="Who uses attention? Private uses attention, attention, attention."),
    ]
    add(ada, other, "private")
    ai.default = {"answer": "Both do [C1, C99]. Dogs too.", "found": True}
    response = ask(ada, ready)
    assert response.status_code == 200, response.text
    answer = response.json()["answer"]
    assert answer["text"] == "Both do [C1]. Dogs too."
    assert [(s["number"], s["paper"]) for s in answer["sources"]] == [(1, 1)]
    assert answer["not_cited"] == [2]
    assert {p["paper"] for p in ai.sent()["passages"]} == {"CatNet", "DogNet"}
    assert "Private" not in str(ai.sent())

    ask(ada, ready, "And why?")
    assert ai.sent()["earlier"] == [
        {"question": "Who uses attention?", "answer": "Both do. Dogs too."}
    ]
    saved = ada.get(f"/api/v1/comparisons/{ready}").json()["questions"]
    assert [q["question"] for q in saved] == ["Who uses attention?", "And why?"]

    # With little space, both papers still get a passage.
    monkeypatch.setattr(service, "PASSAGE_CHARACTERS", 10)
    ask(ada, ready)
    assert [p["paper"] for p in ai.sent()["passages"]] == ["CatNet", "DogNet"]


def test_a_deleted_paper_stays_visible(ada, papers, ready, ai):
    ai.default = GOOD
    write(ada, ready)
    assert ada.delete(f"/api/v1/papers/{papers[1]}").status_code == 204
    comparison = ada.get(f"/api/v1/comparisons/{ready}").json()
    gone = comparison["papers"][1]
    assert (gone["paper_id"], gone["title"]) == (None, "DogNet: Counting dogs")
    assert (gone["items"], gone["missing_parts"]) == ([], [])
    assert comparison["analysis"]["content"]["similarities"]
    assert write(ada, ready, replace=True).json()["code"] == "PAPER_DELETED"
    assert ada.get("/api/v1/comparisons").json()["items"][0]["papers"][1]["is_deleted"] is True

    ai.default = {"answer": "CatNet does [C1].", "found": True}
    assert ask(ada, ready).json()["answer"]["not_cited"] == []


def test_consent_and_privacy(ada, new_user, papers, ready, ai):
    allow_ai(ada, False)
    assert write(ada, ready).json()["code"] == "CONSENT_REQUIRED"
    assert ask(ada, ready).json()["code"] == "CONSENT_REQUIRED"
    bob = new_user("bob")
    allow_ai(bob)
    address = f"/api/v1/comparisons/{ready}"
    assert bob.get("/api/v1/comparisons").json() == {"items": []}
    assert bob.get(address).status_code == 404
    assert bob.delete(address).status_code == 404
    assert write(bob, ready).status_code == 404
    assert ask(bob, ready).status_code == 404
    assert ai.requests == []
    assert ada.delete(address).status_code == 204
    assert ada.get(address).status_code == 404
    assert ada.get(f"/api/v1/papers/{papers[0]}").status_code == 200


def test_names_and_dates():
    long = "A very long title without any colon that goes on and on"
    assert service.short_names(["BERT: Pre-training", "BERT: Again", long]) == [
        "BERT",
        "BERT*",
        "A very long title without any colon that…",
    ]
    assert service.published("1706.03762") == "2017-06"
    assert service.published("cs/9901001") == "1999-01"
    assert service.published("cs.CL/0112017") == "2001-12"
    assert service.published(None) is None


def test_scores_are_not_mixed_up():
    texts = [
        "It reaches 28.4 BLEU on WMT 2014 English-to-German.",
        "It beats GNMT by 0.5 BLEU on WMT'14 English-German, and reaches 25.2 BLEU there.",
        "It is better by 7.7%, 4.6%, and 1.5 F1 on SQuAD.",
    ]
    facts = [prompt.Fact(n, "results", text, []) for n, text in enumerate(texts, start=1)]
    measured = [
        (1, "WMT 2014 English-to-German", "BLEU", "28.4"),
        (2, "WMT'14 English-German", "BLEU", "0.5"),
        (2, "WMT14 English-German", "BLEU", "25.2"),
        (3, "SQuAD", "F1", "1.5"),
    ]
    keys = ("fact", "dataset", "metric", "value")
    answer = prompt.CompareAnswer.model_validate(
        {"measurements": [dict(zip(keys, values, strict=True)) for values in measured]}
    )
    (benchmark,) = prompt.check(answer, facts, ["A", "B", "C"]).benchmarks
    assert [(r.paper, r.value) for r in benchmark.results] == [(1, "28.4"), (2, "25.2")]


def test_all_papers_means_all_papers():
    facts = [prompt.Fact(n, "method", "Uses attention.", []) for n in (1, 2, 3)]
    point = {"text": "All three papers use attention.", "facts": [1, 2]}
    answer = {"differences": [point, point | {"facts": [1, 2, 3]}], "conclusion": [point]}
    content = prompt.check(prompt.CompareAnswer.model_validate(answer), facts, ["A", "B", "C"])
    assert len(content.differences) == 1
    assert content.conclusion is None


def test_details_must_fit_every_paper():
    texts = ["Tested on WMT 2014 with BLEU.", "Tested on WMT'14.", "Tested on SQuAD."]
    facts = [prompt.Fact(n, "results", text, []) for n, text in enumerate(texts, start=1)]

    def keep(text, *numbers):
        answer = prompt.CompareAnswer(differences=[{"text": text, "facts": list(numbers)}])
        points = prompt.check(answer, facts, ["A", "B", "C"]).differences
        return points[0].text if points else ""

    assert (
        keep("Each paper uses WMT 2014. P1 and P2 are similar.", 1, 2, 3) == "A and B are similar."
    )
    assert keep("Both P1 and P2 use WMT 2014.", 1, 2) == "Both A and B use WMT 2014."
    assert keep("Both P1 and P2 report BLEU.", 1, 2) == ""
    assert (
        keep("P1 uses WMT 2014, but P3 uses SQuAD.", 1, 3) == "A uses WMT 2014, but C uses SQuAD."
    )


def test_waiting_for_the_better_model(ada, ready, ai, monkeypatch):
    pauses = []
    monkeypatch.setattr(service.gateway.time, "sleep", pauses.append)
    ai.replies = [httpx2.Response(429, headers={"retry-after": "0.01"}), GOOD]
    assert write(ada, ready).json()["analysis"]["model"] == "qwen/qwen3.8-27b"
    assert len(ai.requests) == 2


def test_five_long_summaries_fit():
    item = {"text": "word " * 300, "sources": []}
    facts = prompt.to_facts([dict.fromkeys(prompt.TOPICS, item)] * 5)
    assert len(facts) == 35
    assert sum(len(fact.text) for fact in facts) <= prompt.MAX_CHARACTERS
