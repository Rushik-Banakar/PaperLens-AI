"""The figure explorer, with a real database and a pretend AI service."""

import json

import httpx2
import pytest
from helpers import PICTURE, FakeParser, add_paper, allow_ai, block

from app.ai import gateway
from app.figures.finder import Figure, find_figures, find_mentions
from app.papers import worker
from app.papers.models import Block
from app.search import indexer

TABLE = "|Model|BLEU|\n|---|---|\n|Ours|28.4|\n|Old|26.30|"
PAPER = {
    "method": "structured",
    "blocks": [
        block("table", "|Ada|Bob|", picture=PICTURE),
        block("heading", "Abstract", level=1),
        block("heading", "3 Model", level=1),
        block(text="The encoder in Figure 1 has 6 layers.", page=3),
        block("figure", "", caption="Figure 1: The model.", page=3, picture=PICTURE),
        block("equation", "y = f(x) (1)", page=3, picture=PICTURE),
        block("heading", "4 Results", level=1),
        block("figure", "", page=4, picture=PICTURE),
        block("figure", "", caption="Figure 2: (left) A. (right) B.", page=4, picture=PICTURE),
        block("table", TABLE, caption="Table 1: BLEU scores.", page=4, picture=PICTURE),
        block(text="Table 1 shows the result.", page=4),
    ],
}
# Passage 1 is the list of authors at the start. Passage 2 mentions Figure 1.
ANALYSIS = {
    "kind": "Diagram",
    "overview": "The model with its encoder.",
    "purpose": "To show the parts.",
    "how_to_read": "From the bottom to the top.",
    "unreadable": None,
    "parts": [
        {"name": "Encoder", "role": "Reads the input.", "source": 2},
        {"name": "Decoder", "role": "Writes the output.", "source": 77},
        {"name": "Empty", "role": ""},
    ],
    "findings": "It has 6 layers. It has 99 heads. It is deep. It wins by about 6 points.",
    "concepts": "Attention",
}
FIGURE, PART, TABLE_1 = 4, 7, 9


@pytest.fixture
def paper_id(ada):
    allow_ai(ada)
    paper_id = add_paper(ada)
    worker.process_next(FakeParser(PAPER))
    indexer.index_next()
    return paper_id


@pytest.fixture
def slept(monkeypatch):
    waits = []
    monkeypatch.setattr(gateway.time, "sleep", waits.append)
    return waits


def url(paper_id, position=FIGURE):
    return f"/api/v1/papers/{paper_id}/figures/{position}"


def analyze(browser, paper_id, position=FIGURE, **request):
    return browser.post(url(paper_id, position), json=request)


def ask(browser, paper_id, question, position=FIGURE):
    return browser.post(url(paper_id, position) + "/questions", json={"question": question})


def message(request) -> dict:
    """What a request said, with or without a picture."""
    content = request["messages"][1]["content"]
    return json.loads(content if isinstance(content, str) else content[0]["text"])


def test_the_list(ada, paper_id):
    listed = ada.get(f"/api/v1/papers/{paper_id}/figures").json()
    # Without the authors, who looked like a table.
    assert [(f["label"], f["part"], f["kind"]) for f in listed["figures"]] == [
        ("Figure 1", 0, "figure"),
        ("Figure 2", 1, "figure"),
        ("Figure 2", 2, "figure"),
        ("Table 1", 0, "table"),
    ]
    first, left, *_ = listed["figures"]
    assert first["section"] == "3 Model"
    assert first["picture"] == {"width": 20, "height": 10}
    assert left["caption"].startswith("Figure 2")


def test_an_analysis_is_checked_and_saved(ada, paper_id, ai):
    before = ada.get(url(paper_id)).json()
    assert before["analysis"] is None
    assert [m["text"] for m in before["mentions"]] == ["The encoder in Figure 1 has 6 layers."]

    ai.default = ANALYSIS
    response = analyze(ada, paper_id)
    assert response.status_code == 200, response.text
    content = response.json()["content"]
    assert content["kind"] == "diagram"
    assert content["from_picture"] is True
    assert [(p["name"], p["place"] and p["place"]["position"]) for p in content["parts"]] == [
        ("Encoder", 3),
        ("Decoder", None),
    ]
    # We found the 6 in the text of the paper. Nobody but the model says 99.
    assert [f["is_confirmed"] for f in content["findings"]] == [True, False, None, False]
    assert content["concepts"] == ["Attention"]
    assert [e["number"] for e in response.json()["equations"]] == ["1"]

    assert analyze(ada, paper_id).json() == response.json()
    assert ada.get(url(paper_id)).json()["analysis"] == response.json()
    assert len(ai.requests) == 1
    assert "can really see" in ai.requests[0]["messages"][0]["content"]
    assert message(ai.requests[0])["caption"] == "Figure 1: The model."

    ai.default = ANALYSIS | {"overview": "A new explanation."}
    again = analyze(ada, paper_id, replace=True).json()
    assert again["content"]["overview"] == "A new explanation."


def test_without_a_model_that_can_see(ada, paper_id, ai):
    ai.replies = [httpx2.Response(503), ANALYSIS]
    content = analyze(ada, paper_id).json()["content"]
    assert content["from_picture"] is False
    # An unknown number from a model that has not seen the figure is invented.
    assert [f["text"] for f in content["findings"]] == ["It has 6 layers.", "It is deep."]
    assert "cannot see the figure" in ai.requests[1]["messages"][0]["content"]
    assert "data:image" not in str(ai.requests[1])


def test_the_same_model_at_the_second_provider_sees_it_too(ada, paper_id, ai, cloudflare):
    ai.replies = [httpx2.Response(503), ANALYSIS]
    assert analyze(ada, paper_id).json()["content"]["from_picture"] is True
    assert ai.models[1] == gateway.CLOUDFLARE_BEST.name
    assert "data:image" in str(ai.requests[1])
    # Thinking would use up twice as much of the free quota.
    assert ai.requests[1]["chat_template_kwargs"] == {"enable_thinking": False}


def test_a_short_wait_for_the_model_that_can_see(ada, paper_id, ai, slept):
    ai.replies = [httpx2.Response(429, headers={"retry-after": "12"}), ANALYSIS]
    assert analyze(ada, paper_id).json()["content"]["from_picture"] is True
    assert ai.models == [gateway.MODELS[0].name] * 2
    assert [round(wait) for wait in slept] == [12]


def test_broken_json_is_worth_another_try(ada, paper_id, ai):
    ai.replies = [httpx2.Response(400), {"overview": ""}, ANALYSIS]
    assert analyze(ada, paper_id).json()["content"]["from_picture"] is True
    assert ai.models == [gateway.MODELS[0].name] * 3


def test_a_missing_bracket_is_repaired(ada, paper_id, ai):
    almost = json.dumps(ANALYSIS)[1:]
    ai.replies = [httpx2.Response(400, json={"error": {"failed_generation": almost}})]
    assert analyze(ada, paper_id).json()["content"]["from_picture"] is True
    assert len(ai.requests) == 1


def test_an_answer_without_the_picture(ada, paper_id, ai):
    guess = {"needs_picture": True, "answer": "The line is lower.", "sources": [1]}
    ai.replies = [httpx2.Response(503), guess, guess]
    answer = ask(ada, paper_id, "Which is lower?").json()["answer"]
    assert (answer["from_picture"], answer["places"]) == (False, [])
    assert "One has to see the picture" in answer["text"]
    assert "needs_picture" in ai.requests[1]["messages"][0]["content"]
    # The next question does not build on the guess.
    ask(ada, paper_id, "Why?")
    assert "needs_picture" not in ai.requests[2]["messages"][0]["content"]
    assert message(ai.requests[2])["earlier"] == []


def test_a_long_wait_is_not_worth_it(ada, paper_id, ai, slept):
    ai.replies = [httpx2.Response(429, headers={"retry-after": "300"}), ANALYSIS, ANALYSIS]
    assert analyze(ada, paper_id).json()["content"]["from_picture"] is False
    # The first model is still paused, so it is not even asked.
    assert analyze(ada, paper_id, TABLE_1).json()["content"]["from_picture"] is False
    assert ai.models == [gateway.MODELS[number].name for number in (0, 1, 1)]
    assert slept == []


def test_a_table_is_compared_with_its_text(ada, paper_id, ai):
    findings = ["Ours has 28.4, more than 26.3 in Table 1.", "Ours has 29.4."]
    ai.default = ANALYSIS | {"kind": "chart", "findings": findings}
    content = analyze(ada, paper_id, TABLE_1).json()["content"]
    assert content["kind"] == "table"
    assert [f["is_confirmed"] for f in content["findings"]] == [True, False]
    assert message(ai.requests[0])["table_text"] == TABLE


def test_a_picture_that_shares_its_caption(ada, paper_id, ai):
    ai.default = ANALYSIS
    analyze(ada, paper_id, PART)
    assert "number 1" in message(ai.requests[0])["note"]


def test_questions(ada, paper_id, ai):
    ai.default = {"answer": "There are 6 layers.", "sources": [2, 50, "x"]}
    first = ask(ada, paper_id, " How many layers? ")
    assert first.status_code == 200, first.text
    assert first.json()["question"] == "How many layers?"
    assert first.json()["answer"] == {
        "text": "There are 6 layers.",
        "from_picture": True,
        "is_confirmed": True,
        "places": [{"section": "3 Model", "page": 3, "position": 3}],
    }
    second = ask(ada, paper_id, "Why?")
    assert message(ai.requests[1])["earlier"] == [
        {"question": "How many layers?", "answer": "There are 6 layers."}
    ]
    assert ada.get(url(paper_id)).json()["questions"] == [first.json(), second.json()]
    assert ada.get(url(paper_id, PART)).json()["questions"] == []
    assert ask(ada, paper_id, "  ").status_code == 422


def test_who_may_ask(ada, paper_id, ai, new_user):
    ai.default = ANALYSIS
    analyze(ada, paper_id)
    bob = new_user("bob")
    allow_ai(bob)
    assert bob.get(url(paper_id)).status_code == 404
    assert bob.get(f"/api/v1/papers/{paper_id}/figures").status_code == 404
    assert analyze(bob, paper_id).status_code == 404
    assert ask(bob, paper_id, "What?").status_code == 404
    assert analyze(ada, paper_id, 3).json()["code"] == "FIGURE_NOT_FOUND"
    assert analyze(ada, paper_id, 0).json()["code"] == "FIGURE_NOT_FOUND"

    allow_ai(ada, allowed=False)
    assert analyze(ada, paper_id).status_code == 200  # Already saved.
    assert analyze(ada, paper_id, TABLE_1).json()["code"] == "CONSENT_REQUIRED"
    assert ask(ada, paper_id, "What?").json()["code"] == "CONSENT_REQUIRED"
    assert ada.get(url(paper_id, TABLE_1)).json()["mentions"] != []  # Works without AI.
    assert len(ai.requests) == 1


def test_reading_the_paper_again_removes_everything(ada, paper_id, ai, owner_connection):
    ai.replies = [ANALYSIS, {"answer": "Yes, it is.", "sources": []}]
    analyze(ada, paper_id)
    ask(ada, paper_id, "Is it?")
    owner_connection.execute("UPDATE papers SET status = 'queued', attempts = 0")
    worker.process_next(FakeParser(PAPER))
    details = ada.get(url(paper_id)).json()
    assert (details["analysis"], details["questions"]) == (None, [])


@pytest.mark.parametrize(
    ("label", "text", "found"),
    [
        ("Figure 1", "See Figure 1.", True),
        ("Figure 1", "See Fig. 1(a) and more", True),
        ("Figure 1", "See Figure 10.", False),
        ("Figure 1", "See Figure 1.2 now", False),
        ("Figure 1", "See Table 1.", False),
        ("Figure 4", "as Figures 3 and 4 show", True),
        ("Figure 4", "as Figs. 2, 3, and 4 show", True),
        ("Table 2", "Table 1 and Table 2", True),
        ("Table 2", "Table 1 has 2 rows", False),
        ("Table IV", "in TABLE IV we", True),
    ],
)
def test_mentions(label, text, found):
    picture = Block(position=1, kind="figure", page=1, text="", caption="")
    blocks = [Block(position=0, kind="paragraph", page=1, text=text, caption=""), picture]
    mentions = find_mentions(blocks, Figure(picture, label, "", ""))
    assert bool(mentions) == found


def test_captions_of_the_wrong_neighbor():
    """Like on page 5 of the ResNet paper."""
    blocks = [
        Block(position=0, kind="figure", page=5, text="", caption=""),
        Block(position=1, kind="paragraph", page=5, text="iter. (1e4)", caption=""),
        Block(position=2, kind="table", page=5, text="|1|", caption="Figure 4. Training."),
        Block(position=3, kind="paragraph", page=5, text="Table 2. Errors.", caption=""),
        Block(position=4, kind="paragraph", page=5, text="Table 3 shows more.", caption=""),
    ]
    figures = find_figures(blocks, {0, 2})
    assert [(f.block.kind, f.label) for f in figures] == [
        ("figure", "Figure 4"),
        ("table", "Table 2"),
    ]


def test_captions():
    captions = {
        "Fig. 3. A cat": "Figure 3",
        "TABLE IV: Results": "Table IV",
        "Figure A.1: More": "Figure A.1",
        "A picture of 3 cats": "",
    }
    for position, (caption, label) in enumerate(captions.items()):
        picture = Block(position=position, kind="figure", page=1, text="", caption=caption)
        (figure,) = find_figures([picture], {position})
        assert figure.label == label
