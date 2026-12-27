"""Cutting papers into passages, making them searchable and finding them."""

import httpx2
import pytest
from helpers import FakeParser, add_paper, allow_ai, block

from app.papers import arxiv, worker
from app.papers.models import Block
from app.search import indexer, local_models, service
from app.search.passages import build_passages, for_prompt

PAPER = {
    "method": "structured",
    "blocks": [
        block("heading", "1 Introduction", level=1),
        block(text="Cats chase mice at night."),
        block("heading", "2 Results", level=1),
        block(text="Our dogs sleep during lunch.", page=2),
        block("heading", "References", level=1),
        block(text="[1] Cats, cats and more cats. 1999."),
    ],
}


def blocks(*parts):
    return [
        Block(position=i, kind=kind, text=text, caption=caption, page=1)
        for i, (kind, text, caption) in enumerate(parts)
    ]


def cut(*parts):
    return build_passages(blocks(*parts), lambda text: len(text.split()))


# --- Passages


def test_short_paragraphs_share_a_passage_but_sections_do_not():
    passages = cut(
        ("heading", "1 A", ""),
        ("paragraph", "one", ""),
        ("list_item", "two", ""),
        ("heading", "2 B", ""),
        ("paragraph", "three", ""),
    )
    assert [(p.section, p.text, p.position, p.last_position) for p in passages] == [
        ("1 A", "one\ntwo", 1, 2),
        ("2 B", "three", 4, 4),
    ]


def test_a_long_paragraph_is_cut_with_some_overlap():
    words = [f"word{i}." for i in range(800)]
    passages = cut(("paragraph", "before", ""), ("paragraph", " ".join(words), ""))
    assert passages[0].text == "before"
    assert all(len(p.text.split()) <= 350 for p in passages)
    assert {p.position for p in passages[1:]} == {1}
    assert set(" ".join(p.text for p in passages[1:]).split()) == set(words)
    first, second = passages[1].text.split(), passages[2].text.split()
    assert 0 < len(set(first) & set(second)) <= 50


def test_tables_and_captions():
    passages = cut(
        ("paragraph", "before", ""),
        ("table", "| a | b |", "Table 1: Scores"),
        ("figure", "", "Figure 1: A cat"),
        ("figure", "", ""),
    )
    assert [p.text for p in passages] == ["before", "Table 1: Scores\n| a | b |", "Figure 1: A cat"]


def test_every_part_of_a_long_table_has_the_caption_and_the_column_names():
    rows = [f"| model{i} | {i} |" for i in range(200)]
    table = "\n".join(["| Model | Score |", "|----------|-------|", *rows])
    passages = cut(("table", table, "Table 1: Scores"))
    start = "Table 1: Scores\n| Model | Score |\n|---|---|\n"
    assert len(passages) > 1
    assert all(p.text.startswith(start) and len(p.text.split()) <= 350 for p in passages)
    assert "\n".join(p.text.removeprefix(start) for p in passages).split("\n") == rows


def test_a_table_with_a_very_long_row_is_still_cut():
    passages = cut(("table", "| a |\n|---|\n| " + "word " * 900 + "|", ""))
    assert all(len(p.text.split()) <= 350 for p in passages)


def test_reference_marks_are_not_sent():
    assert for_prompt("As shown [12, 3] in [4–6] by\nA [1].") == "As shown in by A."


# --- Indexing and searching


def index_all():
    while indexer.index_next():
        pass


@pytest.fixture
def user_id(ada):
    from uuid import UUID

    return UUID(ada.get("/api/v1/me").json()["id"])


def add_ready_paper(browser, article=PAPER, pdf=b"%PDF-1.4 a"):
    from uuid import UUID

    paper_id = add_paper(browser, pdf)
    worker.process_next(FakeParser(article))
    return UUID(paper_id)


def test_a_question_finds_the_right_passage(ada, user_id):
    paper_id = add_ready_paper(ada)
    index_all()
    hits = service.search(user_id, [paper_id], "When do dogs sleep?", 5)
    assert (hits[0].text, hits[0].section, hits[0].page) == (
        "Our dogs sleep during lunch.",
        "2 Results",
        2,
    )
    assert hits[0].score > hits[1].score
    # The references are not searchable.
    assert len(service.search(user_id, [paper_id], "cats 1999", 5)) == 2
    assert service.search(user_id, [paper_id], "the of and '&|<->' :*", 5) != []


def test_a_table_comes_with_the_text_that_mentions_it(ada, user_id, monkeypatch):
    others = [
        part
        for i in range(8)
        for part in (block("heading", f"{i} X", level=1), block(text=f"Dogs sleep well {i}."))
    ]
    article = {
        "method": "structured",
        "blocks": [
            block("heading", "1 Results", level=1),
            block(text="Table 2 shows how long dogs sleep."),
            block("table", "| x | 7 |", caption="Table 2: Hours"),
            block("table", "| y | 8 |", caption="Table 20: Other"),
            *others,
        ],
    }
    paper_id = add_ready_paper(ada, article)
    index_all()
    # Like the real model, which rates tables low.
    monkeypatch.setattr(
        local_models,
        "rate",
        lambda _, texts, __: [("shows" in t) - 9.0 * ("|" in t) for t in texts],
    )
    hits = service.search(user_id, [paper_id], "How long do dogs sleep?", 4)
    assert len(hits) == 4
    assert hits[0].text == "Table 2 shows how long dogs sleep."
    assert [hit.text for hit in hits if "|" in hit.text] == ["Table 2: Hours\n| x | 7 |"]


def test_without_time_for_rating_the_first_order_stays(ada, user_id, monkeypatch):
    paper_id = add_ready_paper(ada)
    index_all()
    monkeypatch.setattr(local_models, "rate", lambda *_: None)
    hits = service.search(user_id, [paper_id], "When do dogs sleep?", 5)
    assert (hits[0].section, hits[0].score) == ("2 Results", None)


def test_other_users_papers_are_never_found(ada, new_user, user_id):
    add_ready_paper(ada)
    bob = new_user("bob")
    of_bob = add_ready_paper(bob)
    index_all()
    assert service.search(user_id, [of_bob], "cats", 5) == []


def test_reading_a_paper_again_makes_a_new_index(ada, user_id):
    paper_id = add_ready_paper(ada, PAPER | {"method": "basic"})
    index_all()
    assert ada.post(f"/api/v1/papers/{paper_id}/retry").status_code == 202
    worker.process_next(FakeParser({"method": "structured", "blocks": [block(text="Birds fly.")]}))
    assert service.search(user_id, [paper_id], "cats", 5) == []
    index_all()
    assert [h.text for h in service.search(user_id, [paper_id], "cats", 5)] == ["Birds fly."]


def test_a_paper_that_always_fails_is_left_alone(ada, monkeypatch, ai):
    allow_ai(ada)
    paper_id = add_ready_paper(ada)

    def fail(_):
        raise MemoryError

    monkeypatch.setattr(local_models, "embed_passages", fail)
    assert [worker._index_next() for _ in range(4)] == [True, True, True, False]
    summary = ada.post(f"/api/v1/papers/{paper_id}/summary", json={"part": "problem"})
    assert summary.json()["code"] == "INDEX_FAILED"
    assert ada.get(f"/api/v1/papers/{paper_id}/article").status_code == 200


def test_a_paper_deleted_while_it_is_indexed(ada, monkeypatch, owner_connection):
    paper_id = add_ready_paper(ada)
    embed = local_models.embed_passages

    def delete_first(texts):
        assert ada.delete(f"/api/v1/papers/{paper_id}").status_code == 204
        return embed(texts)

    monkeypatch.setattr(local_models, "embed_passages", delete_first)
    assert indexer.index_next() is True
    assert owner_connection.execute("SELECT count(*) FROM passages").fetchone() == (0,)


# --- arXiv

FEED = """<feed xmlns="http://www.w3.org/2005/Atom">
<entry><id>http://arxiv.org/abs/1409.0473v7</id><title>Neural  MT</title>
<summary>We align
words.</summary></entry>
<entry><id>http://evil.example/abs/1409.0473</id><title>X</title><summary>Y</summary></entry>
</feed>"""


def test_arxiv_search(monkeypatch):
    urls = []

    def answer(request):
        urls.append(str(request.url))
        return httpx2.Response(200, text=FEED)

    client = httpx2.Client
    monkeypatch.setattr(
        arxiv.httpx2,
        "Client",
        lambda **_: client(transport=httpx2.MockTransport(answer)),
    )
    found = arxiv.search(["self-attention", 'x" OR all:"y'], limit=5)
    assert [(a.arxiv_id, a.title, a.text) for a in found] == [
        ("1409.0473", "Neural MT", "We align words.")
    ]
    query = httpx2.URL(urls[0]).params["search_query"]
    assert query == 'all:"self attention" AND all:"x OR all y"'
