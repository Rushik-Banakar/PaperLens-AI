"""The online demo: guest accounts with copies of the demo papers."""

import psycopg
import pytest
from helpers import PDF, PNG, FakeParser, add_paper, allow_ai, block, upload

from app.core.config import get_demo_settings
from app.demo import data
from app.demo import service as demo
from app.demo.tables import DEMO_ID, TABLES
from app.papers import worker
from app.search import indexer, local_models

REAL_RATE = local_models.rate  # Before the tests replace it.
SECRET = "a-secret-that-is-long-enough-for-this"
PICTURE = {"png": "iVBORw0KGgogcHJldGVuZCBwaWN0dXJl", "width": 20, "height": 10}
ARTICLE = {
    "method": "structured",
    "blocks": [
        block("heading", "1 Cats", level=1),
        block(text="Cats sleep 12 hours."),
        block("figure", "", caption="Figure 1: A cat.", picture=PICTURE),
    ],
}


@pytest.fixture
def demo_file(ada, ai, owner_connection, tmp_path):
    """The papers of an account, with a saved answer."""
    allow_ai(ada)
    paper_id = add_paper(ada)
    worker.process_next(FakeParser(ARTICLE))
    assert indexer.index_next()
    ai.default = "Cats sleep 12 hours [C1]."
    answer = ada.post(
        f"/api/v1/papers/{paper_id}/questions",
        json={"id": "7a1c2b1e-1111-4222-8333-444455556666", "question": "How long?"},
    )
    assert answer.status_code == 200, answer.text
    path = str(tmp_path / "demo.zip")
    data.export_demo(owner_connection, "ada@example.com", path)
    return path


@pytest.fixture
def demo_mode(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("PROXY_SECRET", SECRET)
    get_demo_settings.cache_clear()


@pytest.fixture
def visit(demo_file, demo_mode, owner_connection, new_browser):
    """Return a function that opens the website from a network address."""
    data.import_demo(owner_connection, demo_file)

    def open_website(address="1.2.3.4"):
        browser = new_browser()
        browser.headers |= {"X-Proxy-Secret": SECRET, "X-Visitor-Address": address}
        return browser

    return open_website


def the_paper(browser):
    return browser.get("/api/v1/papers").json()["items"][0]


def test_guests_get_their_own_copy(visit):
    first, second = visit(), visit()
    started = first.post("/api/v1/demo")
    assert started.status_code == 201, started.text
    profile = started.json()
    assert (profile["display_name"], profile["external_ai_consent"]) == ("Guest", True)
    assert second.post("/api/v1/demo").status_code == 201

    paper, other = the_paper(first), the_paper(second)
    assert paper["id"] != other["id"]
    assert second.get(f"/api/v1/papers/{paper['id']}").status_code == 404
    assert first.delete(f"/api/v1/papers/{paper['id']}").status_code == 204
    assert the_paper(second)["id"] == other["id"]


def test_a_copy_has_the_saved_answers_and_pictures(visit, ai):
    guest = visit()
    guest.post("/api/v1/demo")
    paper_id = the_paper(guest)["id"]
    address = f"/api/v1/papers/{paper_id}"
    assert len(guest.get(f"{address}/article").json()["blocks"]) == 3
    assert guest.get(f"{address}/pictures/2").content == PNG
    assert guest.get(f"{address}/pictures/1").status_code == 404
    assert guest.get(f"{address}/pdf").content == PDF

    [conversation] = guest.get(f"{address}/conversations").json()["items"]
    [turn] = guest.get(f"/api/v1/conversations/{conversation['id']}").json()["turns"]
    assert turn["question"] == "How long?"
    assert turn["sources"][0]["paper_id"] == paper_id  # And not the ID in the demo account.

    # New questions work too.
    asked = guest.post(
        f"{address}/questions",
        json={"id": "7a1c2b1e-9999-4222-8333-444455556666", "question": "Do cats sleep?"},
    )
    assert "Cats sleep 12 hours" in asked.text


def test_clicking_again_goes_on_with_the_same_demo(visit):
    guest = visit()
    first = guest.post("/api/v1/demo").json()
    again = guest.post("/api/v1/demo")
    assert (again.status_code, again.json()["id"]) == (200, first["id"])


def test_one_connection_cannot_start_endless_demos(visit, monkeypatch):
    monkeypatch.setattr(demo, "STARTS_PER_CONNECTION", 2)
    for _ in range(2):
        assert visit().post("/api/v1/demo").status_code == 201
    refused = visit().post("/api/v1/demo")
    assert (refused.status_code, refused.json()["code"]) == (429, "TOO_MANY_ATTEMPTS")
    assert visit("5.6.7.8").post("/api/v1/demo").status_code == 201


def test_a_new_visitor_gets_in_when_it_is_full(visit, monkeypatch):
    monkeypatch.setattr(demo, "MAX_GUESTS", 2)
    guests = [visit(f"1.1.1.{number}") for number in range(3)]
    for guest in guests:
        assert guest.post("/api/v1/demo").status_code == 201
    signed_in = [guest.get("/api/v1/me").status_code for guest in guests]
    assert signed_in == [401, 200, 200]  # The oldest one made room.
    # Coming back is easy.
    assert guests[0].post("/api/v1/demo").status_code == 201


def test_old_guests_are_deleted(visit, owner_connection):
    guest = visit()
    guest.post("/api/v1/demo")
    owner_connection.execute("UPDATE users SET created_at = now() - interval '25 hours'")
    assert visit().post("/api/v1/demo").status_code == 201
    emails = [email for (email,) in owner_connection.execute("SELECT email FROM users")]
    assert len([email for email in emails if email.startswith("guest-")]) == 1
    assert {"ada@example.com", data.DEMO_EMAIL} <= set(emails)
    assert guest.get("/api/v1/me").status_code == 401


def test_what_the_demo_does_not_offer(visit):
    guest = visit()
    guest.post("/api/v1/demo")
    details = {"email": "x@example.com", "password": "correct horse battery"}
    paper_id = the_paper(guest)["id"]
    answers = [
        upload(guest),
        guest.post("/api/v1/papers/import", json={"arxiv": "1706.03762"}),
        guest.post(f"/api/v1/papers/{paper_id}/retry"),
        guest.post("/api/v1/auth/login", json=details),
        guest.post("/api/v1/auth/register", json=details | {"display_name": "X"}),
    ]
    assert [answer.json()["code"] for answer in answers] == ["NOT_IN_DEMO"] * 5


def test_only_the_website_may_call_the_api(visit, new_browser):
    direct = new_browser()
    assert direct.post("/api/v1/demo").json()["code"] == "WEBSITE_ONLY"
    direct.headers["X-Proxy-Secret"] = "wrong"
    assert direct.get("/api/v1/me").json()["code"] == "WEBSITE_ONLY"
    assert direct.get("/api/v1/health").status_code == 200


def test_guests_have_a_smaller_daily_limit(visit, monkeypatch):
    monkeypatch.setattr("app.ai.gateway.DEMO_CALLS_PER_DAY", 0)
    guest = visit()
    guest.post("/api/v1/demo")
    asked = guest.post(
        f"/api/v1/papers/{the_paper(guest)['id']}/questions",
        json={"id": "7a1c2b1e-9999-4222-8333-444455556666", "question": "Do cats sleep?"},
    )
    assert "DAILY_LIMIT" in asked.text


def test_without_demo_mode_there_is_no_demo(browser):
    assert browser.post("/api/v1/demo").json()["code"] == "NO_DEMO"


def test_the_demo_account_is_hidden_without_asking(visit, postgres):
    with psycopg.connect(
        host="127.0.0.1",
        port=postgres.get_exposed_port(5432),
        user="app_runtime",
        password="app-test-password",
        dbname="test",
    ) as connection:
        for table in TABLES:
            assert connection.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)
        connection.execute("SET LOCAL app.read_demo = 'on'")
        assert connection.execute("SELECT owner_id FROM papers").fetchone() == (DEMO_ID,)
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "INSERT INTO blocks (id, owner_id, paper_id, position, kind, text, page) "
                "SELECT gen_random_uuid(), owner_id, id, 99, 'paragraph', 'x', 1 FROM papers"
            )


def test_every_table_of_a_paper_is_in_the_demo():
    """A new feature must not be forgotten here."""
    from app.infrastructure.database import Base

    personal = {"notes", "hidden_terms", "paper_files"}
    about_papers = {
        table.name
        for table in Base.metadata.tables.values()
        if any(key.column.table.name in TABLES for key in table.foreign_keys)
    }
    assert about_papers - personal <= set(TABLES)


def test_the_ranking_model_is_off(demo_mode):
    assert REAL_RATE("question", ["passage"], 60) is None
