"""The concept graph, with a real database and a pretend AI service."""

from graphlib import TopologicalSorter
from uuid import uuid4

import pytest
from helpers import PDF, FakeParser, add_paper, allow_ai, block, use_memory

from app.graph import finder
from app.graph.building import MAX_SHOWN, Edge, Graph, PaperMention, Proof
from app.graph.taxonomy import OWN_SUBJECT, known_concepts, subjects
from app.papers import worker
from app.papers.models import Block

ARTICLE = [
    block("title", "GrowNet"),
    block("heading", "1 Introduction", level=1),
    block(text="We compare the Shiny Growth Unit (SGU) with dropout for machine translation."),
    block("heading", "2 The SGU", level=1),
    block(text="The SGU is a layer that uses self-attention [3] inside each block.", page=2),
    block(text="Our model reaches 28 BLEU with beam search and softmax.", page=3),
    block("heading", "References", level=1),
    block(text="A paper about GloVe."),
]
SGU = "shiny growth unit"


def add(browser, blocks=ARTICLE, name=b""):
    paper_id = add_paper(browser, PDF + name)
    worker.process_next(FakeParser({"method": "structured", "blocks": blocks}))
    return paper_id


def graph(browser, **filters):
    response = browser.get("/api/v1/graph", params=filters)
    assert response.status_code == 200, response.text
    return response.json()


def concept(browser, key):
    return browser.get("/api/v1/graph/concept", params={"key": key})


def set_status(browser, key, status):
    return browser.put("/api/v1/graph/status", json={"key": key, "status": status})


def find_links(browser, paper_id):
    return browser.post("/api/v1/graph/links", json={"paper_id": paper_id})


def keys(shown):
    return {c["key"] for c in shown["concepts"]}


def test_the_written_list_is_sound():
    concepts = known_concepts()
    order = list(TopologicalSorter({c.key: c.needs for c in concepts.values()}).static_order())
    assert set(order) == set(concepts)  # No unknown names, and no loops.
    for known in concepts.values():
        assert len(set(known.needs)) == len(known.needs)
        assert not known.needs or known.meaning
    assert concepts["transformer"].subject == "Attention and transformers"
    assert subjects()[0] == "Attention and transformers"
    assert subjects()[-1] == OWN_SUBJECT


class TestGraph:
    def test_the_more_trusted_source_decides(self):
        graph = Graph()
        before = len(graph.edges)
        graph.connect(Edge("softmax", "attention mechanism", "needs", "ai"))
        graph.connect(Edge("attention mechanism", "softmax", "needs", "paper"))
        graph.connect(Edge("softmax", "softmax", "related", "ai"))
        graph.connect(Edge("softmax", "not a concept", "related", "ai"))
        assert len(graph.edges) == before
        assert "softmax" in [edge.first for edge in graph.needs("attention mechanism")]

        graph.add("a", "a")
        graph.connect(Edge("a", "bert", "related", "ai", [Proof("Because.")]))
        graph.connect(Edge("a", "bert", "needs", "paper", [Proof("One.")]))
        graph.connect(Edge("a", "bert", "needs", "ai", [Proof("Two.")]))
        assert graph.related("a") == []
        assert [proof.text for proof in graph.leads_to("a")[0].proofs] == ["One.", "Two."]

    def test_a_path_in_order(self):
        graph = Graph()
        steps = [step.key for step in graph.path_to("self attention").steps]
        assert steps[-1] == "self attention"
        for before, after in [
            ("dot product", "attention mechanism"),
            ("attention mechanism", "query key and value"),
        ]:
            assert steps.index(before) < steps.index(after)

        graph.concepts["attention mechanism"].status = "understood"
        path = graph.path_to("self attention")
        assert [step.key for step in path.steps] == ["query key and value", "self attention"]
        assert path.skipped == ["attention mechanism"]
        # The goal itself is always there, even if it is understood.
        assert graph.path_to("attention mechanism").steps[-1].key == "attention mechanism"

    def test_loops_end(self):
        graph = Graph()
        for name in "abc":
            graph.add(name, name)
        for first, then in ("ab", "bc", "ca"):
            graph.connect(Edge(first, then, "needs", "ai"))
        path = graph.path_to("c")
        assert [step.key for step in path.steps] == ["a", "b", "c"]
        assert path.loops == [("c", "a")]
        assert [step.is_certain for step in path.steps] == [False, False, True]
        assert set(graph.around("c")[0]) == {"a", "b", "c"}

    def test_only_a_part_is_shown(self):
        shown, total = Graph().around("neural network")
        assert len(shown) == MAX_SHOWN < total
        assert shown[0] == "neural network"

    def test_connected_concepts_come_first(self):
        graph = Graph()
        place = PaperMention(uuid4(), "", 9, "", 1, 1)
        for number in range(MAX_SHOWN + 5):
            graph.add(f"n{number}", f"n{number}").papers = [place]
        rare = PaperMention(uuid4(), "", 1, "", 1, 1)
        for key in ("last", "lost", "found"):
            graph.add(key, key).papers = [rare]
        for number in range(0, 24, 2):
            graph.connect(Edge(f"n{number}", f"n{number + 1}", "needs", "ai"))
        graph.connect(Edge("last", "n0", "needs", "ai"))
        graph.connect(Edge("lost", "found", "needs", "ai"))
        shown, total = graph.overview(lambda concept: True)
        assert (len(shown), total) == (MAX_SHOWN, MAX_SHOWN + 8)
        assert {f"n{number}" for number in range(24)} == set(shown)

        # Two concepts lose their only connection here, and "last" has one.
        graph.concepts["n1"].papers = []
        shown, _ = graph.overview(lambda concept: concept.key != "n3")
        assert "last" in shown
        assert "n2" not in shown


def test_concepts_come_from_the_papers(ada):
    paper = add(ada)
    shown = graph(ada)
    assert keys(shown) == {
        SGU,
        "dropout",
        "machine translation",
        "self attention",
        "bleu",
        "beam search",
        "softmax",
    }
    assert {"first": "machine translation", "then": "bleu", "kind": "needs", "origin": "list"} in (
        shown["edges"]
    )
    assert shown["papers"] == [{"paper_id": paper, "title": "GrowNet", "can_link": True}]
    assert len(shown["names"]) > 200

    detail = concept(ada, SGU).json()
    assert detail["subject"] == OWN_SUBJECT
    assert detail["meaning"] == ""
    # The section about it is a better place than the first mention.
    assert detail["papers"] == [
        {
            "paper_id": paper,
            "title": "GrowNet",
            "count": 3,
            "section": "2 The SGU",
            "page": 2,
            "position": 4,
        }
    ]
    assert concept(ada, "dropout").json()["meaning"].startswith("Switches off")


def test_filters(ada):
    use_memory(ada)
    first = add(ada)
    second = add(ada, [block(text="We use dropout and Adam.")], b"2")
    assert keys(graph(ada, paper_id=second)) == {"dropout", "adam"}
    assert len(concept(ada, "dropout").json()["papers"]) == 2
    assert keys(graph(ada, paper_id=first, subject="Training")) == {"dropout"}
    set_status(ada, "dropout", "understood")
    assert keys(graph(ada, status="understood")) == {"dropout"}
    around = graph(ada, around="dropout")
    assert {"dropout", "regularization", "overfitting"} <= keys(around)
    assert "adam" not in keys(around)
    assert ada.get("/api/v1/graph", params={"around": "nothing"}).status_code == 404

    ada.post(f"/api/v1/papers/{second}/hidden-terms", json={"term": "Adam"})
    assert keys(graph(ada, paper_id=second)) == {"dropout"}


def test_only_the_user_changes_a_status(ada):
    use_memory(ada)
    add(ada)
    assert concept(ada, "softmax").json()["status"] == "unknown"
    assert concept(ada, "softmax").json()["status"] == "unknown"  # Opening it changes nothing.
    for status in ("learning", "understood", "unknown", "unknown"):
        assert set_status(ada, "softmax", status).status_code == 204
        assert concept(ada, "softmax").json()["status"] == status
    assert set_status(ada, "softmax", "expert").status_code == 422
    assert set_status(ada, "nothing", "learning").json()["code"] == "CONCEPT_NOT_FOUND"


def test_sentences_with_two_concepts():
    sentences = finder.find_sentences(_blocks(ARTICLE), {SGU, "dropout", "self attention", "bleu"})
    pairs = [(s.first, s.second) for s in sentences]
    assert ("self-attention", "Shiny Growth Unit") in pairs
    assert ("dropout", "Shiny Growth Unit") in pairs
    assert not any("BLEU" in pair for pair in pairs)


def _blocks(items):
    fields = ("kind", "level", "text", "caption", "page")
    return [
        Block(position=position, **{name: item[name] for name in fields})
        for position, item in enumerate(items)
    ]


def test_connections_are_saved(ada, ai):
    use_memory(ada)
    paper = add(ada)
    assert find_links(ada, paper).json()["code"] == "CONSENT_REQUIRED"
    allow_ai(ada)
    listed = finder.find_sentences(_blocks(ARTICLE), {c["key"] for c in graph(ada)["concepts"]})
    number = next(i for i, s in enumerate(listed, 1) if s.first == "self-attention")
    other = next(
        i
        for i, s in enumerate(listed, 1)
        if (s.first, s.second) == ("dropout", "Shiny Growth Unit")
    )
    pair = ("dropout", "machine translation")
    translation = next(i for i, s in enumerate(listed, 1) if (s.first, s.second) == pair)
    ai.default = {
        "links": [
            {"number": number, "relation": "b_needs_a"},
            {"number": other, "relation": "related"},
            {"number": 99, "relation": "related"},
            {"number": number + 100, "relation": "loves"},
            {"number": translation, "relation": "b_needs_a"},
        ]
    }
    response = find_links(ada, paper)
    assert response.json() == {"found": 3}, response.text
    assert ai.sent()["sentences"][number - 1]["b"] == "Shiny Growth Unit"

    assert "[3]" not in ai.sent()["sentences"][number - 1]["sentence"]

    detail = concept(ada, SGU).json()
    assert [(c["concept"]["key"], c["origin"]) for c in detail["needs"]] == [
        ("self attention", "paper")
    ]
    proof = detail["needs"][0]["proofs"][0]
    assert proof["text"] == "The SGU is a layer that uses self-attention [3] inside each block."
    assert (proof["paper_id"], proof["page"], proof["position"]) == (paper, 2, 4)
    assert [c["concept"]["key"] for c in detail["related"]] == ["dropout"]
    assert detail["path"]["steps"][-1]["concept"]["key"] == SGU
    # Our own list knows what translation needs, so the AI cannot add to it.
    translation = concept(ada, "machine translation").json()
    assert [c["origin"] for c in translation["needs"]] == ["list"]
    assert "dropout" in [c["concept"]["key"] for c in translation["related"]]
    assert graph(ada)["papers"][0]["can_link"] is False

    # A second time costs nothing.
    find_links(ada, paper)
    assert len(ai.requests) == 1

    # Without the paper, its connections are gone. The own status stays.
    set_status(ada, "softmax", "understood")
    ada.delete(f"/api/v1/papers/{paper}")
    assert graph(ada)["concepts"] == []
    assert concept(ada, SGU).status_code == 404
    assert concept(ada, "softmax").json()["status"] == "understood"


def test_explanations_add_suggestions(ada, ai):
    paper = add(ada)
    allow_ai(ada)
    ai.default = {
        "definition": "A unit that grows and shines.",
        "prerequisites": [
            {"term": "LSTM", "reason": "It has gates."},
            {"term": "gardening", "reason": "Plants grow too."},
        ],
    }
    request = {"paper_id": paper, "term": "SGU", "depth": "beginner"}
    explanation = ada.post("/api/v1/explanations", json=request)
    assert explanation.status_code == 200, explanation.text

    detail = concept(ada, SGU).json()
    assert detail["meaning"] == "A unit that grows and shines."
    assert detail["is_meaning_by_ai"] is True
    assert {(c["concept"]["name"], c["origin"]) for c in detail["needs"]} == {
        ("long short-term memory", "ai"),
        ("gardening", "ai"),
    }
    uncertain = {s["concept"]["key"] for s in detail["path"]["steps"] if not s["is_certain"]}
    assert uncertain == {"long short term memory", "gardening"}

    # A reported explanation no longer counts.
    ada.post(f"/api/v1/explanations/{explanation.json()['id']}/report")
    assert concept(ada, SGU).json()["needs"] == []


def test_users_are_separate(ada, new_user, owner_connection):
    use_memory(ada)
    paper = add(ada)
    set_status(ada, "softmax", "understood")
    graph(ada)
    bob = new_user("bob")
    shown = graph(bob)
    assert shown["concepts"] == shown["papers"] == []
    assert SGU not in {c["key"] for c in shown["names"]}
    assert concept(bob, SGU).status_code == 404
    assert concept(bob, "softmax").json()["status"] == "unknown"
    assert find_links(bob, paper).status_code == 404

    owner_connection.execute("DELETE FROM users WHERE email = 'ada@example.com'")
    for table in ("paper_concepts", "concept_statuses"):
        count = owner_connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        assert count == 0


@pytest.mark.parametrize("path", ["graph", "graph/concept?key=softmax"])
def test_visitors_see_nothing(browser, path):
    assert browser.get(f"/api/v1/{path}").status_code == 401
