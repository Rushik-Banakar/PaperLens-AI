"""Reading an article and saving notes, tested against a real database."""

import pytest
from helpers import ARTICLE, PDF, PNG, FakeParser, add_paper, block, get_paper

from app.notes import service
from app.papers import worker

# The first letter takes one place in Python but two in JavaScript.
TEXT = "\U0001d465 is a vector. Attention is all you need."
PAPER = ARTICLE | {"blocks": [*ARTICLE["blocks"], block(text=TEXT, page=2)]}
LAST = len(PAPER["blocks"]) - 1


@pytest.fixture
def paper_id(ada):
    paper_id = add_paper(ada)
    worker.process_next(FakeParser(PAPER))
    return paper_id


def save(browser, **fields):
    return browser.post("/api/v1/notes", json=fields)


def highlight(browser, paper_id, **changes):
    place = {"paper_id": paper_id, "position": LAST, "start_offset": 15, "end_offset": 24}
    return save(browser, kind="highlight", **(place | changes))


def list_notes(browser, query="") -> list[dict]:
    return browser.get(f"/api/v1/notes?{query}").json()["items"]


# --- Reading


def test_article_is_in_reading_order(ada, paper_id):
    article = ada.get(f"/api/v1/papers/{paper_id}/article").json()
    assert article["paper"]["title"] == "A Very Good Paper"
    assert [b["position"] for b in article["blocks"]] == [0, 1, 2, 3, 4]
    assert article["blocks"][3]["picture"] == {"width": 20, "height": 10}
    assert article["blocks"][4]["text"] == TEXT
    assert article["blocks"][4]["picture"] is None

    picture = ada.get(f"/api/v1/papers/{paper_id}/pictures/3")
    assert (picture.content, picture.headers["content-type"]) == (PNG, "image/png")
    assert picture.headers["x-content-type-options"] == "nosniff"
    assert ada.get(f"/api/v1/papers/{paper_id}/pictures/4").status_code == 404


def test_unfinished_papers_cannot_be_read(ada):
    waiting = add_paper(ada)
    assert ada.get(f"/api/v1/papers/{waiting}/article").json()["code"] == "NOT_READY"
    progress = {"position": 1, "percent": 1}
    assert ada.put(f"/api/v1/papers/{waiting}/progress", json=progress).status_code == 409


def test_reading_position_is_remembered(ada, paper_id):
    other = add_paper(ada, PDF + b"2")
    worker.process_next(FakeParser())
    assert ada.get("/api/v1/papers?sort=read").json()["items"] == []

    for paper, position in ((paper_id, 2), (other, 1), (paper_id, 3)):
        body = {"position": position, "percent": 60}
        assert ada.put(f"/api/v1/papers/{paper}/progress", json=body).status_code == 204
    recent = ada.get("/api/v1/papers?sort=read").json()["items"]
    assert [paper["id"] for paper in recent] == [paper_id, other]
    assert (recent[0]["read_position"], recent[0]["read_percent"]) == (3, 60)
    wrong = ada.put(f"/api/v1/papers/{paper_id}/progress", json={"position": 1, "percent": 101})
    assert wrong.status_code == 422


# --- Notes


def test_highlight_keeps_the_exact_words(ada, paper_id):
    note = highlight(ada, paper_id).json()
    assert note["quote"] == TEXT[15:24] == "Attention"
    assert (note["section"], note["page"]) == ("1 Introduction", 2)
    assert (note["paper_title"], note["body"]) == ("A Very Good Paper", "")
    assert list_notes(ada, f"paper_id={paper_id}") == [note]


def test_saving_the_same_place_twice_keeps_one(ada, paper_id):
    assert highlight(ada, paper_id).json()["id"] == highlight(ada, paper_id).json()["id"]
    bookmark = {"kind": "bookmark", "paper_id": paper_id, "position": 1}
    first, second = save(ada, **bookmark).json(), save(ada, **bookmark).json()
    assert first["id"] == second["id"]
    assert first["quote"] == "1 Introduction"
    assert len(list_notes(ada)) == 2


@pytest.mark.parametrize(
    "fields",
    [
        {"kind": "note", "body": "  "},
        {"kind": "note", "body": "a\x00b"},
        {"kind": "note", "body": "x" * 20_001},
        {"kind": "note", "body": "x", "position": 1},
        {"kind": "highlight", "position": 4},
        {"kind": "highlight", "position": 4, "start_offset": 5, "end_offset": 5},
        {"kind": "highlight", "position": 4, "start_offset": 0, "end_offset": 999},
        {"kind": "highlight", "position": 99, "start_offset": 0, "end_offset": 1},
        {"kind": "bookmark"},
        {"kind": "sticker", "position": 1},
    ],
)
def test_incomplete_notes_are_refused(ada, paper_id, fields):
    assert save(ada, paper_id=paper_id, **fields).status_code == 422
    assert list_notes(ada) == []


def test_editing_a_note(ada):
    note = save(ada, kind="note", body=" First idea ").json()
    assert (note["body"], note["paper_id"], note["revision"]) == ("First idea", None, 1)
    address = f"/api/v1/notes/{note['id']}"

    edited = ada.patch(address, json={"expected_revision": 1, "body": "Better idea"}).json()
    assert (edited["body"], edited["revision"]) == ("Better idea", 2)
    assert edited["updated_at"] > note["updated_at"]
    old = ada.patch(address, json={"expected_revision": 1, "body": "From another tab"})
    assert old.json()["code"] == "VERSION_CONFLICT"
    empty = ada.patch(address, json={"expected_revision": 2, "body": ""})
    assert empty.json()["code"] == "EMPTY_NOTE"

    assert ada.delete(address).status_code == 204
    assert ada.delete(address).status_code == 404


def test_search_and_filter(ada, paper_id):
    save(ada, kind="note", body="100% sure about softmax")
    save(ada, kind="bookmark", paper_id=paper_id, position=1)
    highlight(ada, paper_id)
    highlight(ada, paper_id, body="Why does this work?")

    def kinds(query):
        return [note["kind"] for note in list_notes(ada, query)]

    assert kinds("") == ["highlight", "highlight", "bookmark", "note"]
    assert kinds("show=written") == ["highlight", "note"]
    assert kinds("show=highlight") == ["highlight", "highlight"]
    assert kinds("search=SOFTMAX") == ["note"]
    assert kinds("search=%25") == ["note"]
    assert kinds("search=very good") == ["highlight", "highlight", "bookmark"]
    assert kinds("limit=1&offset=3") == ["note"]


def test_number_of_notes_is_limited(ada, monkeypatch):
    monkeypatch.setattr(service, "MAX_NOTES_PER_PAPER", 1)
    save(ada, kind="note", body="one")
    assert save(ada, kind="note", body="two").json()["code"] == "TOO_MANY_NOTES"


def test_own_words_survive_when_the_paper_is_deleted(ada, paper_id):
    highlight(ada, paper_id)
    save(ada, kind="bookmark", paper_id=paper_id, position=1)
    kept = highlight(ada, paper_id, body="My thought").json()
    assert ada.delete(f"/api/v1/papers/{paper_id}").status_code == 204
    assert list_notes(ada) == [kept | {"paper_id": None}]


def test_notes_survive_when_the_paper_is_processed_again(ada, owner_connection):
    paper_id = add_paper(ada)
    worker.process_next(FakeParser(PAPER | {"method": "basic"}))
    note = highlight(ada, paper_id).json()
    assert ada.post(f"/api/v1/papers/{paper_id}/retry").status_code == 202
    worker.process_next(FakeParser(PAPER))
    assert get_paper(ada, paper_id)["status"] == "ready"
    assert list_notes(ada, f"paper_id={paper_id}") == [note]


def test_other_users_cannot_read_or_change_anything(ada, new_user, paper_id):
    note = highlight(ada, paper_id).json()
    eve = new_user("eve")
    assert eve.get(f"/api/v1/papers/{paper_id}/article").status_code == 404
    assert eve.get(f"/api/v1/papers/{paper_id}/pictures/3").status_code == 404
    progress = {"position": 1, "percent": 1}
    assert eve.put(f"/api/v1/papers/{paper_id}/progress", json=progress).status_code == 404
    assert highlight(eve, paper_id).status_code == 404
    assert save(eve, kind="note", body="x", paper_id=paper_id).status_code == 404
    assert list_notes(eve) == list_notes(eve, f"paper_id={paper_id}") == []
    change = {"expected_revision": 1, "body": "changed"}
    assert eve.patch(f"/api/v1/notes/{note['id']}", json=change).status_code == 404
    assert eve.delete(f"/api/v1/notes/{note['id']}").status_code == 404
    assert list_notes(ada) == [note]


def test_notes_need_a_signed_in_user(browser):
    assert browser.get("/api/v1/notes").status_code == 401
    assert save(browser, kind="note", body="x").status_code == 401
