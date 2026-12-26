"""Summaries, with a real database and a pretend AI service."""

import httpx2
import pytest
from helpers import FakeParser, add_paper, allow_ai, block

from app.papers import worker
from app.papers.models import Block
from app.search import indexer
from app.summaries import prompt, service

PAPER = {
    "method": "structured",
    "blocks": [
        block("heading", "Abstract", level=1),
        block(text="We propose the Transformer."),
        block("heading", "1 Introduction", level=1),
        block(text="Recurrent models are slow."),
        block("heading", "2 Results", level=1),
        block("heading", "2.1 Translation", level=2),
        block(text="It reaches 28.4 BLEU on 4,500 sentences.", page=3),
        block("heading", "References", level=1),
        block(text="[1] Somebody."),
    ],
}
OUTCOME = {
    "results": {"text": "It reaches 28.4 BLEU. It costs 99 dollars.", "sources": [3]},
    "contributions": {"text": "A new model.", "sources": []},
    "limitations": {"text": "", "sources": []},
    "extra": {"text": "Not asked.", "sources": [1]},
}


@pytest.fixture
def paper_id(ada):
    allow_ai(ada)
    paper_id = add_paper(ada)
    worker.process_next(FakeParser(PAPER))
    indexer.index_next()
    return paper_id


def summarize(browser, paper_id, part="outcome", **changes):
    return browser.post(f"/api/v1/papers/{paper_id}/summary", json={"part": part} | changes)


def get_summary(browser, paper_id):
    return browser.get(f"/api/v1/papers/{paper_id}/summary").json()


def test_a_part_is_checked_and_saved(ada, paper_id, ai):
    assert get_summary(ada, paper_id)["parts"] == []
    ai.default = OUTCOME
    response = summarize(ada, paper_id)
    assert response.status_code == 200, response.text
    items = {item["topic"]: item for item in response.json()["items"]}
    assert list(items) == ["results", "contributions", "limitations", "future"]
    assert items["results"] == {
        "topic": "results",
        "text": "It reaches 28.4 BLEU.",  # Nobody mentioned 99 dollars.
        "sources": [{"section": "2.1 Translation", "page": 3, "position": 6}],
    }
    # Without a source, and without an answer: "not reported".
    assert [items[name]["text"] for name in ("contributions", "limitations", "future")] == [""] * 3

    assert summarize(ada, paper_id).json() == response.json()
    assert get_summary(ada, paper_id)["parts"] == [response.json()]
    assert len(ai.requests) == 1
    assert "[1] Somebody" not in str(ai.requests)


def test_a_section(ada, paper_id, ai):
    sections = get_summary(ada, paper_id)["sections"]
    assert [s["title"] for s in sections] == ["Abstract", "1 Introduction", "2 Results"]
    ai.default = {"summary": {"text": "It reaches 28.4 BLEU on 4500 sentences.", "sources": [1]}}
    written = summarize(ada, paper_id, sections[2]["part"]).json()
    assert written["items"][0]["text"] == "It reaches 28.4 BLEU on 4500 sentences."
    assert written["coverage"] == 100
    assert [p["section"] for p in ai.sent()["passages"]] == ["2.1 Translation"]
    assert summarize(ada, paper_id, "section-99").status_code == 404
    assert summarize(ada, paper_id, "everything").status_code == 422


def test_a_long_section_is_only_read_in_part(ada, ai, owner_connection):
    allow_ai(ada)
    paper_id = add_paper(ada)
    long = [block(text=f"Part{i} " + "word " * 300) for i in range(20)]
    worker.process_next(
        FakeParser({"method": "structured", "blocks": [block("heading", "1 All", level=1), *long]})
    )
    indexer.index_next()
    ai.default = {"section": "1 All", "text": "Words.", "sources": [1]}  # Seen in reality.
    written = summarize(ada, paper_id, "section-0").json()
    assert 20 < written["coverage"] < 40
    sent = [p["text"].split()[0] for p in ai.sent()["passages"]]
    assert sent[0] == "Part0" and int(sent[-1].removeprefix("Part")) > 14


def test_writing_again_keeps_the_old_text_until_the_new_one_is_there(ada, paper_id, ai):
    ai.default = OUTCOME
    old = summarize(ada, paper_id).json()
    ai.replies = [httpx2.Response(500), httpx2.Response(500)]
    assert summarize(ada, paper_id, replace=True).json()["code"] == "AI_UNAVAILABLE"
    assert get_summary(ada, paper_id)["parts"] == [old]
    ai.default = {"results": {"text": "Better.", "sources": [1]}}
    new = summarize(ada, paper_id, replace=True).json()
    assert get_summary(ada, paper_id)["parts"] == [new]
    assert new["items"][0]["text"] == "Better."


def test_nothing_useful_is_not_saved(ada, paper_id, ai):
    ai.default = {"results": {"text": "I made this up.", "sources": [77]}}
    assert summarize(ada, paper_id).json()["code"] == "NOTHING_WRITTEN"
    assert get_summary(ada, paper_id)["parts"] == []


def test_consent_and_privacy(ada, new_user, paper_id, ai):
    ai.default = OUTCOME
    saved = summarize(ada, paper_id).json()
    allow_ai(ada, False)
    assert summarize(ada, paper_id, "problem").json()["code"] == "CONSENT_REQUIRED"
    assert summarize(ada, paper_id).json() == saved
    bob = new_user("bob")
    allow_ai(bob)
    assert summarize(bob, paper_id).status_code == 404
    assert bob.get(f"/api/v1/papers/{paper_id}/summary").status_code == 404
    assert len(ai.requests) == 1


def test_an_old_version_is_marked(ada, paper_id, ai, monkeypatch):
    ai.default = OUTCOME
    assert summarize(ada, paper_id).json()["is_outdated"] is False
    monkeypatch.setattr(prompt, "VERSION", prompt.VERSION + 1)
    assert get_summary(ada, paper_id)["parts"][0]["is_outdated"] is True


def test_sections_without_numbers():
    texts = [("heading", "Why"), ("paragraph", "a"), ("heading", "How"), ("paragraph", "b")]
    blocks = [
        Block(position=i, kind=kind, level=1, text=text, caption="", page=1)
        for i, (kind, text) in enumerate(texts)
    ]
    assert [s.title for s in service.find_sections(blocks)] == ["Why", "How"]
    assert service.find_sections([]) == []
