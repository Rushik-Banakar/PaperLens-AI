"""Adding papers and processing them, tested against a real database.

The PDF parser itself has its own tests in the "parser" folder. Here a fake one answers.
"""

import base64
import json
import socket
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import httpx2
import pytest

from app.core.errors import AppError
from app.papers import arxiv, service, worker
from app.papers.parser_client import (
    CheckResult,
    ParserClient,
    ParserFailed,
    PdfRejected,
    ReadResult,
    Stopped,
)

PDF = b"%PDF-1.4 pretend paper"
PNG = b"\x89PNG\r\n\x1a\n pretend picture"
PASSWORD = "correct horse battery"


def block(kind="paragraph", text="Some text.", **changes) -> dict:
    values = {"kind": kind, "level": None, "text": text, "caption": "", "page": 1, "picture": None}
    return values | changes


PICTURE = {"png": base64.b64encode(PNG).decode(), "width": 20, "height": 10}
ARTICLE = {
    "method": "structured",
    "blocks": [
        block("heading", "A Very Good Paper", level=1),
        block("heading", "1 Introduction", level=1),
        block(),
        block("figure", "", caption="Figure 1: A cat.", picture=PICTURE),
    ],
}


class FakeParser:
    """Answers like the real parser. "during_read" runs while the paper is being read."""

    def __init__(self, article=ARTICLE, problem=None, during_read=lambda: None):
        self.article, self.problem, self.during_read = article, problem, during_read

    def check(self, pdf, keep_going):
        assert pdf.startswith(b"%PDF-")
        if self.problem:
            raise self.problem
        return CheckResult(page_count=7)

    def read(self, pdf, keep_going):
        self.during_read()
        if not keep_going():
            raise Stopped
        return ReadResult.model_validate(self.article)


@pytest.fixture
def new_user(new_browser):
    def sign_up(name):
        browser = new_browser()
        details = {"email": f"{name}@example.com", "password": PASSWORD, "display_name": name}
        assert browser.post("/api/v1/auth/register", json=details).status_code == 201
        return browser

    return sign_up


@pytest.fixture
def ada(new_user):
    return new_user("ada")


def upload(browser, pdf=PDF, name="my_paper.pdf"):
    return browser.post(
        "/api/v1/papers",
        content=pdf,
        headers={"Content-Type": "application/pdf", "X-File-Name": name},
    )


def add_paper(browser, pdf=PDF) -> str:
    response = upload(browser, pdf)
    assert response.status_code == 202, response.text
    return response.json()["paper"]["id"]


def get_paper(browser, paper_id) -> dict:
    return browser.get(f"/api/v1/papers/{paper_id}").json()


# --- Upload


def test_uploaded_paper_waits_for_processing(ada):
    answer = upload(ada, name="%E8%AB%96%E6%96%87_final.pdf").json()
    assert answer["already_existed"] is False
    paper = answer["paper"]
    assert paper["file_name"] == "\u8ad6\u6587_final.pdf"
    assert paper["title"] == "\u8ad6\u6587 final"
    assert (paper["status"], paper["byte_count"], paper["page_count"]) == ("queued", len(PDF), None)

    pdf = ada.get(f"/api/v1/papers/{paper['id']}/pdf")
    assert pdf.content == PDF
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.headers["x-content-type-options"] == "nosniff"


def test_paths_and_line_breaks_are_removed_from_file_names(ada):
    paper = upload(ada, name="..%2F..%2Fetc%5Cpa%0D%0Aper.pdf").json()["paper"]
    assert paper["file_name"] == "paper.pdf"
    assert ada.get(f"/api/v1/papers/{paper['id']}/pdf").status_code == 200


def test_same_file_twice_gives_the_same_paper(ada):
    first = add_paper(ada)
    second = upload(ada, name="other_name.pdf").json()
    assert second["already_existed"] is True
    assert second["paper"]["id"] == first
    assert ada.get("/api/v1/papers").json()["total"] == 1


def test_same_file_uploaded_at_the_same_moment(ada):
    with ThreadPoolExecutor(4) as pool:
        answers = [r.json() for r in pool.map(lambda _: upload(ada), range(4))]
    assert len({answer["paper"]["id"] for answer in answers}) == 1
    assert [answer["already_existed"] for answer in answers].count(False) == 1


def test_wrong_and_large_files_are_refused(ada):
    assert upload(ada, b"hello").json()["code"] == "NOT_A_PDF"
    assert upload(ada, b"").status_code == 415
    assert upload(ada, b"%PDF-" + b"x" * service.MAX_BYTES).status_code == 413
    assert ada.get("/api/v1/papers").json() == {"items": [], "total": 0}


def test_library_has_a_limit(ada, monkeypatch):
    monkeypatch.setattr(service, "MAX_PAPERS", 1)
    add_paper(ada)
    assert upload(ada, PDF + b"2").json()["code"] == "LIBRARY_FULL"
    assert upload(ada).json()["already_existed"] is True
    assert ada.get("/api/v1/papers").json()["total"] == 1


# --- Library


def test_library_search_filter_and_pages(ada):
    for number in range(3):
        upload(ada, PDF + bytes([number]), name=f"cats_{number}.pdf")
    upload(ada, PDF + b"other", name="100%25_dogs.pdf")

    def titles(query):
        return [paper["title"] for paper in ada.get(f"/api/v1/papers?{query}").json()["items"]]

    assert titles("") == ["100% dogs", "cats 2", "cats 1", "cats 0"]
    assert titles("search=CATS&limit=2") == ["cats 2", "cats 1"]
    assert titles("search=cats&limit=2&offset=2") == ["cats 0"]
    assert titles("search=%25") == ["100% dogs"]
    assert titles("status=ready") == []
    assert ada.get("/api/v1/papers?limit=1").json()["total"] == 4


def test_other_users_cannot_see_or_touch_a_paper(ada, new_user):
    paper_id = add_paper(ada)
    eve = new_user("eve")
    address = f"/api/v1/papers/{paper_id}"
    assert eve.get("/api/v1/papers").json()["total"] == 0
    for response in (
        eve.get(address),
        eve.get(f"{address}/pdf"),
        eve.post(f"{address}/cancel"),
        eve.post(f"{address}/retry"),
        eve.delete(address),
    ):
        assert response.status_code == 404
    # The same file in two libraries is two separate papers.
    assert add_paper(eve) != paper_id
    assert get_paper(ada, paper_id)["status"] == "queued"


def test_papers_need_a_signed_in_user(browser):
    assert browser.get("/api/v1/papers").status_code == 401
    assert upload(browser).status_code == 401


def test_deleting_removes_everything(ada, owner_connection):
    def count_rows():
        tables = ("papers", "paper_files", "blocks", "block_pictures")
        return [owner_connection.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tables]

    paper_id = add_paper(ada)
    worker.process_next(FakeParser())
    assert count_rows() == [1, 1, 4, 1]
    assert ada.delete(f"/api/v1/papers/{paper_id}").status_code == 204
    assert ada.get(f"/api/v1/papers/{paper_id}").status_code == 404
    assert count_rows() == [0, 0, 0, 0]

    add_paper(ada)
    worker.process_next(FakeParser())
    assert ada.request("DELETE", "/api/v1/me", json={"password": PASSWORD}).status_code == 204
    assert count_rows() == [0, 0, 0, 0]


# --- Processing


def test_processing_saves_the_article(ada, owner_connection):
    paper_id = add_paper(ada)
    stages = []
    look = FakeParser(during_read=lambda: stages.append(get_paper(ada, paper_id)))

    assert worker.process_next(look) is True
    assert worker.process_next(look) is False

    assert (stages[0]["status"], stages[0]["stage"]) == ("processing", "reading")
    paper = get_paper(ada, paper_id)
    assert (paper["status"], paper["stage"], paper["page_count"]) == ("ready", None, 7)
    assert paper["title"] == "A Very Good Paper"
    assert (paper["problem"], paper["can_retry"]) == (None, False)
    blocks = owner_connection.execute("SELECT kind, caption FROM blocks ORDER BY position")
    assert [row[0] for row in blocks] == ["heading", "heading", "paragraph", "figure"]
    assert owner_connection.execute("SELECT png FROM block_pictures").fetchone()[0] == PNG


def test_section_names_are_not_used_as_the_title(ada):
    paper_id = add_paper(ada)
    article = {"method": "structured", "blocks": [block("heading", "Abstract", level=1)]}
    worker.process_next(FakeParser(article))
    assert get_paper(ada, paper_id)["title"] == "my paper"


def test_unusable_pdf_is_explained(ada):
    paper_id = add_paper(ada)
    worker.process_next(FakeParser(problem=PdfRejected("NO_TEXT")))
    paper = get_paper(ada, paper_id)
    assert paper["status"] == "failed"
    assert "Scanned" in paper["problem"]
    assert paper["can_retry"] is False
    assert ada.post(f"/api/v1/papers/{paper_id}/retry").status_code == 409


def test_backup_reading_can_be_retried_and_replaced(ada, owner_connection):
    paper_id = add_paper(ada)
    worker.process_next(FakeParser(ARTICLE | {"method": "basic"}))
    paper = get_paper(ada, paper_id)
    assert (paper["status"], paper["can_retry"]) == ("partial", True)

    assert ada.post(f"/api/v1/papers/{paper_id}/retry").json()["status"] == "queued"
    worker.process_next(FakeParser())
    assert get_paper(ada, paper_id)["status"] == "ready"
    assert owner_connection.execute("SELECT count(*) FROM blocks").fetchone()[0] == 4


def test_parser_failure_can_be_retried(ada):
    paper_id = add_paper(ada)
    worker.process_next(FakeParser(problem=ParserFailed("no answer")))
    paper = get_paper(ada, paper_id)
    assert (paper["status"], paper["can_retry"]) == ("failed", True)


@pytest.mark.parametrize("action", ["cancel", "delete"])
def test_cancel_or_delete_while_reading(ada, owner_connection, action):
    paper_id = add_paper(ada)
    address = f"/api/v1/papers/{paper_id}"

    def interrupt():
        response = ada.delete(address) if action == "delete" else ada.post(f"{address}/cancel")
        assert response.status_code in (200, 204)

    worker.process_next(FakeParser(during_read=interrupt))
    assert owner_connection.execute("SELECT count(*) FROM blocks").fetchone()[0] == 0
    if action == "cancel":
        assert get_paper(ada, paper_id)["status"] == "canceled"
        assert ada.post(f"{address}/cancel").status_code == 409
        assert ada.post(f"{address}/retry").status_code == 202


def test_crashed_worker_is_replaced_and_cannot_save_late(ada, owner_connection):
    paper_id = add_paper(ada)
    crashed = worker._claim_next()
    assert worker._claim_next() is None  # Still claimed.

    owner_connection.execute("UPDATE papers SET claimed_until = now() - interval '1 second'")
    assert worker.process_next(FakeParser()) is True
    assert get_paper(ada, paper_id)["status"] == "ready"
    with pytest.raises(Stopped):
        worker._publish(crashed, ReadResult.model_validate(ARTICLE))


def test_paper_that_always_crashes_the_worker_is_given_up(ada, owner_connection):
    paper_id = add_paper(ada)
    owner_connection.execute("UPDATE papers SET attempts = 3")
    worker.process_next(FakeParser())
    assert get_paper(ada, paper_id)["status"] == "failed"


def test_two_workers_take_different_papers(ada):
    add_paper(ada)
    add_paper(ada, PDF + b"2")
    with ThreadPoolExecutor(2) as pool:
        claims = list(pool.map(lambda _: worker._claim_next(), range(2)))
    assert len({claim.paper_id for claim in claims}) == 2


def test_worker_knows_every_table_it_needs():
    # The worker runs without the rest of the app, so check it in a fresh Python process.
    code = (
        "import app.papers.worker\n"
        "from app.infrastructure.database import Base\n"
        "print([table.name for table in Base.metadata.sorted_tables])"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert "block_pictures" in result.stdout, result.stderr


# --- Talking to the parser


def parser_that_answers(answer: bytes) -> ParserClient:
    ours, theirs = socket.socketpair()

    def reply():
        with theirs, theirs.makefile("rb") as stream:
            stream.read(json.loads(stream.readline())["size"])
            theirs.sendall(answer)

    threading.Thread(target=reply, daemon=True).start()
    client = ParserClient("unused")
    client._connect = lambda: ours
    return client


def packed(answer) -> bytes:
    data = json.dumps(answer).encode()
    return len(data).to_bytes(8, "big") + data


def test_parser_answers_are_understood():
    result = parser_that_answers(packed(ARTICLE)).read(PDF, lambda: True)
    assert result.blocks[3].picture.png == PNG
    with pytest.raises(PdfRejected, match="NO_TEXT"):
        parser_that_answers(packed({"error": "NO_TEXT"})).check(PDF, lambda: True)


NOT_PNG = PICTURE | {"png": base64.b64encode(b"<svg>").decode()}


@pytest.mark.parametrize(
    "answer",
    [
        b"",
        packed("nonsense"),
        (10**15).to_bytes(8, "big"),
        packed({"method": "structured", "blocks": []}),
        packed({"method": "structured", "blocks": [block(kind="script")]}),
        packed({"method": "structured", "blocks": [block(text="a\x00b")]}),
        packed({"method": "structured", "blocks": [block("figure", picture=NOT_PNG)]}),
    ],
)
def test_strange_parser_answers_are_refused(answer):
    with pytest.raises(ParserFailed):
        parser_that_answers(answer).read(PDF, lambda: True)


# --- arXiv


@pytest.mark.parametrize(
    ("text", "arxiv_id"),
    [
        ("1706.03762", "1706.03762"),
        (" arXiv:1706.03762v7 ", "1706.03762v7"),
        ("https://arxiv.org/abs/1706.03762", "1706.03762"),
        ("https://www.arxiv.org/pdf/2005.11401v4.pdf", "2005.11401v4"),
        ("arxiv.org/abs/math.GT/0309136?context=math", "math.GT/0309136"),
    ],
)
def test_arxiv_links_and_ids(text, arxiv_id):
    assert arxiv.read_arxiv_id(text) == arxiv_id


@pytest.mark.parametrize(
    "text",
    [
        "hello",
        "https://evil.example/abs/1706.03762",
        "https://arxiv.org.evil.example/abs/1706.03762",
        "https://evil.example/?x=https://arxiv.org/abs/1706.03762",
        "http://169.254.169.254/latest",
        "1706.03762/../../x",
    ],
)
def test_other_addresses_are_refused(ada, text):
    response = ada.post("/api/v1/papers/import", json={"arxiv": text})
    assert response.json()["code"] == "INVALID_ARXIV"


FEED = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Attention
  Is All You Need</title><author><name>Ashish Vaswani</name></author></entry></feed>"""


@pytest.fixture
def fake_arxiv(monkeypatch):
    """Replace the internet. Returns the answers by address, and the opened addresses."""
    answers = {
        "https://arxiv.org/pdf/1706.03762": httpx2.Response(200, content=PDF),
        "https://export.arxiv.org/api/query?id_list=1706.03762": httpx2.Response(200, content=FEED),
    }
    opened = []

    def handle(request):
        opened.append(str(request.url))
        return answers[str(request.url)]

    real_client = httpx2.Client
    transport = httpx2.MockTransport(handle)
    monkeypatch.setattr(
        arxiv.httpx2, "Client", lambda **options: real_client(transport=transport, **options)
    )
    return answers, opened


def test_import_from_arxiv(ada, fake_arxiv):
    _, opened = fake_arxiv
    answer = ada.post("/api/v1/papers/import", json={"arxiv": "1706.03762"}).json()
    paper = answer["paper"]
    assert paper["title"] == "Attention Is All You Need"
    assert (paper["authors"], paper["arxiv_id"]) == (["Ashish Vaswani"], "1706.03762")

    opened.clear()
    again = ada.post("/api/v1/papers/import", json={"arxiv": "arXiv:1706.03762"}).json()
    assert (again["already_existed"], opened) == (True, [])

    worker.process_next(FakeParser())
    assert get_paper(ada, paper["id"])["title"] == "Attention Is All You Need"


def test_import_works_without_the_details(ada, fake_arxiv):
    answers, _ = fake_arxiv
    answers["https://export.arxiv.org/api/query?id_list=1706.03762"] = httpx2.Response(500)
    answer = ada.post("/api/v1/papers/import", json={"arxiv": "1706.03762"}).json()
    assert answer["paper"]["title"] == "arXiv:1706.03762"


@pytest.mark.parametrize(
    "target",
    [
        "http://127.0.0.1/",
        "https://evil.example/",
        "http://arxiv.org/pdf/1",
        "https://arxiv.org:22/",
        "https://arxiv.org@evil.example/",
    ],
)
def test_redirects_to_other_places_are_not_followed(fake_arxiv, target):
    answers, opened = fake_arxiv
    start = "https://arxiv.org/pdf/1706.03762"
    answers[start] = httpx2.Response(302, headers={"location": target})
    with pytest.raises(AppError) as problem:
        arxiv.download("1706.03762")
    assert problem.value.code == "ARXIV_UNAVAILABLE"
    assert opened == [start]


def test_redirects_inside_arxiv_are_followed(fake_arxiv):
    answers, _ = fake_arxiv
    start = "https://arxiv.org/pdf/1706.03762"
    answers[start] = httpx2.Response(301, headers={"location": "/pdf/1706.03762v7"})
    answers[start + "v7"] = httpx2.Response(200, content=PDF)
    assert arxiv.download("1706.03762").pdf == PDF


def test_arxiv_problems_are_explained(fake_arxiv, monkeypatch):
    answers, _ = fake_arxiv
    monkeypatch.setattr(arxiv, "MAX_BYTES", 10)
    with pytest.raises(AppError, match="larger than 25 MB"):
        arxiv.download("1706.03762")
    answers["https://arxiv.org/pdf/1706.03762"] = httpx2.Response(404)
    with pytest.raises(AppError, match="no paper with this ID"):
        arxiv.download("1706.03762")
