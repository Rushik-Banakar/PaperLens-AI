"""Conversations, with a real database and a pretend AI service."""

import json
from uuid import UUID, uuid4

import httpx2
import pytest
from helpers import FakeParser, add_paper, allow_ai, block

from app.chat import service
from app.chat.prompt import AnswerReader, check_marks
from app.chat.schemas import AskRequest
from app.core.errors import AppError
from app.papers import arxiv, worker
from app.papers.arxiv import Abstract
from app.search import indexer, local_models

PAPER = {
    "method": "structured",
    "blocks": [
        block("heading", "1 Introduction", level=1),
        block(text="Attention scores are divided by the square root [7] of the dimension."),
        block(text="This keeps the softmax gradients large, which helps training.", page=2),
        block("heading", "2 Results", level=1),
        block(text="The model reaches 28.4 BLEU.", page=3),
    ],
}
QUESTION = "Why are attention scores divided by the square root?"
ANSWER = (
    "It keeps the softmax gradients large [C1]. See also [C9] and [C1, C2].\n\n- One\n- Two\n"
    "---\n1. What is the BLEU score of the model?\n- Why do large gradients help?\n"
)


@pytest.fixture(autouse=True)
def default_reply(ai):
    ai.default = ANSWER


def make_ready(browser, article=PAPER, pdf=b"%PDF-1.4 a"):
    paper_id = add_paper(browser, pdf)
    worker.process_next(FakeParser(article))
    while indexer.index_next():
        pass
    return paper_id


@pytest.fixture
def paper_id(ada):
    allow_ai(ada)
    return make_ready(ada)


def ask(browser, paper_id, question=QUESTION, **changes):
    request = {"id": str(uuid4()), "question": question} | changes
    return browser.post(f"/api/v1/papers/{paper_id}/questions", json=request)


def events_of(response):
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    return [json.loads(line[6:]) for line in response.text.split("\n\n") if line]


def turn_of(response):
    last = events_of(response)[-1]
    assert last["type"] == "done"
    return last["turn"]


# --- Asking


def test_a_question_is_answered_live_with_sources(ada, paper_id, ai):
    events = events_of(ask(ada, paper_id))
    assert [e.get("stage", e["type"]) for e in events if e["type"] != "text"] == [
        "accepted",
        "searching",
        "writing",
        "done",
    ]
    assert events[0]["turn"]["status"] == "writing"
    shown = "".join(e["text"] for e in events if e["type"] == "text")
    assert shown.strip() == ANSWER.split("\n---")[0]

    turn = events[-1]["turn"]
    assert turn["status"] == "complete"
    # [C9] was never sent, so it is removed.
    assert turn["answer"] == shown.strip().replace(" [C9]", "").replace("[C1, C2]", "[C1][C2]")
    assert [s["number"] for s in turn["sources"]] == [1, 2]
    # The passage has two paragraphs. The second one fits the statement.
    first = turn["sources"][0]
    assert (first["position"], first["page"], first["section"]) == (2, 2, "1 Introduction")
    assert first["quote"].startswith("This keeps the softmax")
    assert turn["follow_ups"] == [
        "What is the BLEU score of the model?",
        "Why do large gradients help?",
    ]

    saved = ada.get(f"/api/v1/conversations/{turn['conversation_id']}").json()
    assert (saved["title"], saved["turns"]) == (QUESTION, [turn])


def test_what_is_sent_to_the_ai(ada, paper_id, ai):
    ask(ada, paper_id)
    sent = ai.sent()
    assert sent["question"] == QUESTION
    assert (sent["passages"][0]["number"], sent["passages"][0]["kind"]) == ("C1", "paper")
    assert "[7]" not in sent["passages"][0]["text"]  # Not our source number 7.
    assert "ada" not in json.dumps(sent)


def test_a_follow_up_knows_the_conversation(ada, paper_id, ai):
    first = turn_of(ask(ada, paper_id))
    again = turn_of(ask(ada, paper_id, "And why?", conversation_id=first["conversation_id"]))
    assert again["conversation_id"] == first["conversation_id"]
    assert len(ai.requests) == 2  # The earlier question made the search strong enough.
    earlier = ai.sent()["earlier"]
    assert [turn["question"] for turn in earlier] == [QUESTION]
    assert "[C" not in earlier[0]["answer"]

    turn_of(ask(ada, paper_id, "Attention scores?"))  # A new conversation starts empty.
    assert ai.sent()["earlier"] == []
    listed = ada.get(f"/api/v1/papers/{paper_id}/conversations").json()["items"]
    assert [item["title"] for item in listed] == ["Attention scores?", QUESTION]


def test_a_weak_search_is_rephrased_once(ada, paper_id, ai):
    ai.replies = [{"query": "BLEU of the model"}]
    events = events_of(ask(ada, paper_id, "How good?"))
    stages = [event["stage"] for event in events if event["type"] == "stage"]
    assert stages == ["searching", "rephrasing", "searching", "writing"]
    assert ai.sent()["passages"][0]["text"] == "The model reaches 28.4 BLEU."
    assert ai.sent()["question"] == "How good?"

    ai.requests.clear()
    ai.replies = [{"query": "still nothing useful"}]
    ask(ada, paper_id, "Weather tomorrow?")
    assert len(ai.requests) == 2


def test_a_question_about_the_whole_paper_gets_the_abstract_and_conclusion(ada, ai):
    allow_ai(ada)
    appendix = [
        part
        for i in range(8)
        for part in (
            block("heading", f"Appendix {i}", level=1),
            block(text=f"Main results of task {i}."),
        )
    ]
    article = {
        "method": "structured",
        "blocks": [
            block("heading", "Abstract", level=1),
            block(text="We teach cats to read."),
            *appendix,
            block("heading", "7 Conclusion", level=1),
            block(text="Cats can read well."),
        ],
    }
    paper_id = make_ready(ada, article)
    ask(ada, paper_id, "What are the main results?")
    texts = [passage["text"] for passage in ai.sent()["passages"]]
    assert texts[:2] == ["We teach cats to read.", "Cats can read well."]
    assert len(texts) == 6
    assert all(text.startswith("Main results") for text in texts[2:])

    ask(ada, paper_id, "What is the result of task 3?")
    texts = [passage["text"] for passage in ai.sent()["passages"]]
    assert texts[0].startswith("Main results")  # Only the search decides.


def test_a_question_that_the_paper_does_not_answer(ada, paper_id, ai):
    ai.default = "NOT_FOUND\nThe paper does not mention the price [C1]."
    events = events_of(ask(ada, paper_id))
    assert "NOT" not in "".join(e.get("text", "") for e in events)
    turn = events[-1]["turn"]
    assert turn["status"] == "not_found"
    assert turn["answer"] == "The paper does not mention the price [C1]."


def test_selected_text_always_comes_along(ada, paper_id, ai):
    passage = {"position": 4, "quote": "28.4 BLEU"}
    turn = turn_of(ask(ada, paper_id, "Is this good?", passage=passage))
    assert turn["passage"] == passage
    assert ai.sent()["selected_text"] == "28.4 BLEU"
    assert ai.sent()["passages"][0]["text"] == "The model reaches 28.4 BLEU."

    wrong = ask(ada, paper_id, passage={"position": 4, "quote": "99.9 BLEU"})
    assert (wrong.status_code, wrong.json()["code"]) == (422, "PLACE_NOT_FOUND")


def test_the_last_question_can_be_answered_again(ada, paper_id, ai):
    turn_id = str(uuid4())
    first = turn_of(ask(ada, paper_id, id=turn_id))
    ai.default = "A better answer [C1]."
    changes = {"id": turn_id, "conversation_id": first["conversation_id"]}
    again = turn_of(ask(ada, paper_id, **changes))
    assert (again["id"], again["answer"]) == (turn_id, "A better answer [C1].")
    assert ai.sent()["earlier"] == []
    saved = ada.get(f"/api/v1/conversations/{first['conversation_id']}").json()
    assert saved["turns"] == [again]


# --- Paper + sources


def test_other_sources_are_only_used_when_asked(ada, paper_id, ai, monkeypatch):
    other = {"method": "structured", "blocks": [block(text="Attention scores need scaling.")]}
    other_id = make_ready(ada, other, b"%PDF-1.4 b")
    searched = []

    def search(terms, limit):
        searched.append(terms)
        return [
            Abstract("1409.0473", "Alignment", "Attention scores divided by things."),
            Abstract("1111.1111", "Birds", "They fly."),
        ]

    monkeypatch.setattr(arxiv, "search", search)
    question = f"{QUESTION} And softmax?"
    ask(ada, paper_id, question)
    assert searched == []
    assert {p["kind"] for p in ai.sent()["passages"]} == {"paper"}

    ai.default = "From elsewhere [C3][C4]."
    turn = turn_of(ask(ada, paper_id, question, mode="sources"))
    assert searched == [["attention weight", "softmax"]]  # Only technical terms.
    library, outside = turn["sources"]
    assert (library["kind"], library["paper_id"]) == ("library", other_id)
    assert (outside["kind"], outside["arxiv_id"]) == ("arxiv", "1409.0473")
    assert outside["position"] is None


def test_other_sources_without_the_ranking_model(ada, paper_id, ai, monkeypatch):
    """The online demo has no memory for it."""
    monkeypatch.setattr(local_models, "rate", lambda *_: None)
    fitting = "Attention scores are divided by the square root with softmax."
    make_ready(
        ada, {"method": "structured", "blocks": [block(text="Cats sleep all day.")]}, b"%PDF-1.4 b"
    )
    make_ready(ada, {"method": "structured", "blocks": [block(text=fitting)]}, b"%PDF-1.4 c")
    abstracts = [Abstract("1111.1111", "Birds", "They fly."), Abstract("1409.0473", "The", fitting)]
    monkeypatch.setattr(arxiv, "search", lambda terms, limit: abstracts)
    ask(ada, paper_id, f"{QUESTION} And softmax?", mode="sources")
    outside = [p for p in ai.sent()["passages"] if p["kind"] != "paper"]
    assert [(p["kind"], p["text"].splitlines()[-1]) for p in outside] == [
        ("library", fitting),
        ("arxiv", fitting),
    ]


def test_arxiv_problems_do_not_stop_the_answer(ada, paper_id, monkeypatch):
    def fail(terms, limit):
        raise AppError(503, "ARXIV_UNAVAILABLE", "x")

    monkeypatch.setattr(arxiv, "search", fail)
    turn = turn_of(ask(ada, paper_id, f"{QUESTION} softmax", mode="sources"))
    assert turn["status"] == "complete"
    assert "arXiv did not answer" in turn["problem"]


# --- Stopping and problems


def test_a_stopped_answer_is_kept_but_not_complete(ada, paper_id):
    user_id = UUID(ada.get("/api/v1/me").json()["id"])
    job = service.accept(user_id, UUID(paper_id), AskRequest(id=uuid4(), question=QUESTION))
    events = service.answer(job)
    for event in events:
        if event["type"] == "text":
            break
    job.stop.set()
    events.close()
    saved = ada.get(f"/api/v1/conversations/{job.turn.conversation_id}").json()["turns"][0]
    assert (saved["status"], saved["sources"]) == ("stopped", [])
    assert saved["answer"].startswith("It keeps the softmax gradients")
    assert "[" not in saved["answer"]


def test_only_one_answer_at_a_time(ada, paper_id, owner_connection):
    turn = turn_of(ask(ada, paper_id))
    follow_up = {"conversation_id": turn["conversation_id"]}
    owner_connection.execute("UPDATE turns SET status = 'writing'")
    assert ask(ada, paper_id, **follow_up).json()["code"] == "STILL_WRITING"
    # After a crash of the server, the conversation goes on.
    owner_connection.execute("UPDATE turns SET started_at = now() - interval '4 minutes'")
    assert turn_of(ask(ada, paper_id, **follow_up))["status"] == "complete"


def test_when_the_ai_fails(ada, paper_id, ai):
    ai.replies = [httpx2.Response(500), ANSWER]
    assert turn_of(ask(ada, paper_id))["model"] == ai.models[1]

    used_up = httpx2.Response(429, headers={"retry-after": "300"})
    ai.replies = [used_up, httpx2.Response(500), httpx2.Response(500)]
    failed = turn_of(ask(ada, paper_id))
    assert (failed["status"], failed["answer"]) == ("failed", "")
    assert failed["question"] == QUESTION
    assert "busy" in failed["problem"] and "in 5 minutes" in failed["problem"]


def test_a_broken_stream_does_not_start_again(ada, paper_id, ai):
    begin = json.dumps({"choices": [{"delta": {"content": "The beginning [C1]"}}]})
    ai.replies = [httpx2.Response(200, text=f'data: {begin}\n\ndata: {{"error": {{}}}}\n\n')]
    turn = turn_of(ask(ada, paper_id))
    assert (turn["status"], turn["answer"]) == ("failed", "The beginning")
    assert len(ai.requests) == 1


def test_problems_that_are_known_before(ada, ai):
    paper_id = add_paper(ada)
    assert ask(ada, paper_id).json()["code"] == "CONSENT_REQUIRED"
    allow_ai(ada)
    assert ask(ada, paper_id).json()["code"] == "NOT_READY"
    worker.process_next(FakeParser(PAPER))
    assert ask(ada, paper_id).json()["code"] == "NOT_INDEXED"
    assert ask(ada, paper_id, " ").status_code == 422
    assert ask(ada, paper_id, "x" * 1001).status_code == 422
    assert ada.get(f"/api/v1/papers/{paper_id}/conversations").json() == {"items": []}
    assert ai.requests == []


# --- Privacy


def test_other_users_see_nothing(ada, new_user, paper_id):
    turn = turn_of(ask(ada, paper_id))
    url = f"/api/v1/conversations/{turn['conversation_id']}"
    bob = new_user("bob")
    allow_ai(bob)
    of_bob = make_ready(bob)
    assert bob.get(url).status_code == 404
    assert bob.delete(url).status_code == 404
    assert bob.get(f"/api/v1/papers/{paper_id}/conversations").status_code == 404
    assert ask(bob, paper_id).status_code == 404
    assert ask(bob, of_bob, conversation_id=turn["conversation_id"]).status_code == 404
    assert ask(bob, of_bob, id=turn["id"]).status_code == 409
    assert ada.get(url).status_code == 200


def test_deleting(ada, paper_id, owner_connection):
    turn = turn_of(ask(ada, paper_id))
    url = f"/api/v1/conversations/{turn['conversation_id']}"
    assert ada.delete(url).status_code == 204
    assert ada.get(url).status_code == 404
    ask(ada, paper_id)
    assert ada.delete(f"/api/v1/papers/{paper_id}").status_code == 204
    for table in ("conversations", "turns", "passages"):
        assert owner_connection.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)


# --- Reading the model's answer


@pytest.mark.parametrize(
    "text, shown, found, follow_ups",
    [
        ("Yes.\n- a\n- b", "Yes.\n- a\n- b", True, []),
        ("Yes.\n---\nWhy is it so?", "Yes.", True, ["Why is it so?"]),
        ("NOT_FOUND\n\nSorry.", "Sorry.", False, []),
        ("NOT_FOUND", "", False, []),
        ("NOTHING is lost.", "NOTHING is lost.", True, []),
        ("No.", "No.", True, []),
    ],
)
def test_reading_an_answer_piece_by_piece(text, shown, found, follow_ups):
    reader = AnswerReader()
    pieces = "".join(reader.feed(letter) for letter in text)
    assert reader.answer == shown
    assert pieces.strip() == shown or text == "No."
    assert (reader.was_found, reader.follow_ups) == (found, follow_ups)


def test_marks_in_other_styles():
    assert check_marks("A 【C2】 b [C1; 3] c [C0] [12]", 3) == (
        "A [C2] b [C1][C3] c [12]",
        [1, 2, 3],
    )


@pytest.mark.parametrize(
    ("answer", "found"),
    [
        ("The provided passages do not contain a score for this dataset.", False),
        ("The paper does not report results with Adam. They use SGD [C1].", False),
        ("The value is not explicitly stated in the text.", False),
        ("No, the authors do not use dropout [C1].", True),
        ("They do not include a bias term [C2].", True),
        ("The score is 28.4 [C1]. The paper does not mention the cost.", True),
    ],
)
def test_a_missing_answer_is_recognized_without_the_marker(answer, found):
    reader = AnswerReader()
    reader.feed(answer)
    assert reader.was_found is found
