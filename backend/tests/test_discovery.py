"""Finding new papers, with pretend answers from arXiv and OpenAlex."""

import threading
from uuid import uuid4
from xml.etree import ElementTree

import httpx2
import pytest
from helpers import PDF, upload

from app.core.errors import AppError
from app.discovery import service, sources
from app.discovery.papers import FoundPaper, merge
from app.papers import arxiv

ABSTRACT = "We study cats. Our retrieval improves accuracy. The end."


def entry(arxiv_id, title, author="Ada Lovelace", year=2020, more=""):
    return f"""<entry><id>http://arxiv.org/abs/{arxiv_id}v2</id><title>{title}</title>
    <summary>{ABSTRACT}</summary><published>{year}-05-01T00:00:00Z</published>
    <author><name>{author}</name></author>{more}</entry>"""


def work(number, title, **changes):
    words = {word: [place] for place, word in enumerate(ABSTRACT.split())}
    return {
        "id": f"https://openalex.org/W{number}",
        "display_name": title,
        "publication_year": 2021,
        "authorships": [{"author": {"display_name": "A. Lovelace"}}],
        "primary_location": {"source": {"display_name": "NeurIPS"}, "landing_page_url": None},
        "best_oa_location": None,
        "open_access": {"is_oa": False},
        "cited_by_count": 5,
        "ids": {},
        "doi": f"https://doi.org/10.1/{number}",
        "abstract_inverted_index": words,
    } | changes


class FakeSources:
    def __init__(self):
        self.entries, self.answers, self.feeds, self.requests = [], [], [], []
        self.arxiv_works = True

    def fetch_feed(self, query, timeout=8):
        self.feeds.append(query)
        if not self.arxiv_works:
            raise AppError(503, "ARXIV_UNAVAILABLE", "No.")
        feed = '<feed xmlns="http://www.w3.org/2005/Atom">' + "".join(self.entries) + "</feed>"
        return ElementTree.fromstring(feed)

    def handle(self, request):
        assert request.url.host == "api.openalex.org"
        self.requests.append(dict(request.url.params))
        answer = self.answers.pop(0) if self.answers else []
        if isinstance(answer, httpx2.Response):
            return answer
        return httpx2.Response(200, json={"results": answer})


@pytest.fixture
def web(monkeypatch):
    fake = FakeSources()
    client = lambda: httpx2.Client(transport=httpx2.MockTransport(fake.handle))  # noqa: E731
    monkeypatch.setattr(sources, "new_client", client)
    monkeypatch.setattr(arxiv, "fetch_feed", fake.fetch_feed)
    monkeypatch.setattr(sources, "cache", sources.Cache())
    return fake


def search(browser, question="retrieval accuracy", **filters):
    return browser.post("/api/v1/discovery/search", json={"question": question} | filters)


def related(browser, **paper):
    return browser.get("/api/v1/discovery/related", params=paper)


def test_search_joins_both_sources(ada, web):
    web.entries = [entry("2001.00001", "Cats"), entry("2001.00002", "Retrieval accuracy")]
    ids = {"arxiv": "https://arxiv.org/abs/2001.00002"}
    web.answers = [[work(1, "Retrieval Accuracy!", ids=ids), work(2, "Better <i>retrieval</i>")]]
    response = search(ada)
    assert response.status_code == 200, response.text
    papers = {paper["title"]: paper for paper in response.json()["papers"]}
    assert set(papers) == {"Cats", "Retrieval accuracy", "Better retrieval"}
    both = papers["Retrieval accuracy"]
    assert both["sources"] == ["arxiv", "openalex"]
    assert (both["citations"], both["year"], both["venue"]) == (5, 2020, "NeurIPS")
    assert both["link"] == "https://arxiv.org/abs/2001.00002"
    assert both["reason"] == "Our retrieval improves accuracy."
    assert papers["Cats"]["citations"] is None
    other = papers["Better retrieval"]
    assert (other["abstract"], other["is_open"]) == (ABSTRACT, False)
    assert other["link"] == "https://doi.org/10.1/2"
    assert response.json()["has_more"] is False


def test_the_best_match_is_first(ada, web, monkeypatch):
    web.entries = [entry("2001.00001", "One"), entry("2001.00002", "Two", "Bob")]
    monkeypatch.setattr(service.local_models, "rate", lambda *_: [0.1, 0.9])
    assert [p["title"] for p in search(ada).json()["papers"]] == ["Two", "One"]
    monkeypatch.setattr(service.local_models, "rate", lambda *_: None)  # Too busy.
    assert [p["title"] for p in search(ada).json()["papers"]] == ["One", "Two"]


def test_a_slow_computer_does_not_stop_the_search(ada, web, monkeypatch):
    web.entries = [entry("2001.00001", "One"), entry("2001.00002", "Two", "Bob")]
    wait = threading.Event()
    monkeypatch.setattr(service, "MAX_WAIT", 0.05)
    monkeypatch.setattr(service.local_models, "rate", lambda *_: wait.wait(5) and [0, 1])
    assert [p["title"] for p in search(ada).json()["papers"]] == ["One", "Two"]
    wait.set()


def test_famous_papers_and_exact_titles_move_up(ada, web, monkeypatch):
    web.answers = [
        [
            work(1, "Attention is all we need", cited_by_count=0),
            work(2, "Attention, please", cited_by_count=100_000),
            work(3, "Attention Is All You Need", cited_by_count=1),
        ]
    ]
    monkeypatch.setattr(service.local_models, "rate", lambda *_: [5, 3, 4])
    papers = search(ada, "attention is all you need").json()["papers"]
    assert [paper["openalex_id"] for paper in papers] == ["W3", "W2", "W1"]


def test_filters(ada, web):
    search(ada, domain="vision", year_from=2019, year_to=2021, only_open=True, page=2)
    assert web.feeds[0]["search_query"] == (
        '(all:"retrieval" OR all:"accuracy") AND (cat:cs.CV)'
        " AND submittedDate:[201901010000 TO 202112312359]"
    )
    assert web.feeds[0]["start"] == sources.PAGE_SIZE
    assert web.requests[0]["search"] == "retrieval accuracy"
    assert web.requests[0]["filter"].split(",")[2:] == [
        "primary_topic.subfield.id:1707",
        "publication_year:2019-2021",
        "open_access.is_oa:true",
    ]
    assert web.requests[0]["page"] == "2"


def test_one_source(ada, web):
    search(ada, source="arxiv")
    assert (len(web.feeds), len(web.requests)) == (1, 0)


def test_the_same_search_is_remembered(ada, web, new_user):
    search(ada)
    search(ada)
    search(new_user("bob"))
    assert (len(web.feeds), len(web.requests)) == (1, 1)
    search(ada, year_from=2020)
    assert (len(web.feeds), len(web.requests)) == (2, 2)


def test_problems_with_the_sources(ada, web):
    web.entries = [entry("2001.00001", "Cats")]
    web.answers = [httpx2.Response(429), httpx2.Response(500), httpx2.Response(200, text="?")]
    first = search(ada).json()
    assert len(first["papers"]) == 1
    assert "no more free requests" in first["problems"][0]
    assert search(ada).json()["problems"] == ["OpenAlex did not answer."]  # Not remembered.

    web.arxiv_works = False
    failed = search(ada, "something else")
    assert (failed.status_code, failed.json()["code"]) == (503, "SOURCES_UNAVAILABLE")
    assert failed.json()["retryable"] is True


@pytest.mark.parametrize(
    "request_",
    [
        {"question": " "},
        {"question": "?!"},
        {"page": 6},
        {"year_from": 2022, "year_to": 2020},
        {"domain": "cooking"},
        {"source": "google"},
    ],
)
def test_wrong_searches(ada, web, request_):
    assert search(ada, **request_).status_code == 422
    assert web.requests == []


def test_the_users_copy_is_marked(ada, web, new_user):
    title = "A long title about retrieval"
    paper_id = upload(ada, name=f"{title}.pdf").json()["paper"]["id"]
    web.entries = [entry("2001.00001", title.upper())]
    assert search(ada).json()["papers"][0]["paper_id"] == paper_id
    assert search(new_user("bob")).json()["papers"][0]["paper_id"] is None


def test_unsafe_links_are_not_used(ada, web):
    bad = {"landing_page_url": "javascript:alert(1)", "source": None}
    web.answers = [[work(7, "X", doi=None, primary_location=bad, best_oa_location=bad)]]
    assert search(ada).json()["papers"][0]["link"] == "https://openalex.org/W7"


# --- Related papers


def links(*numbers):
    return [f"https://openalex.org/W{number}" for number in numbers]


def center(references, similar):
    record = {"id": links(1)[0], "display_name": "The center"}
    return record | {"referenced_works": references, "related_works": similar}


def test_related_papers(ada, web):
    numbers = range(10, 17)
    web.answers = [
        [center([], []), center(links(*numbers), links(30, 31))],
        [work(n, f"Reference {n}", cited_by_count=n) for n in numbers]
        # 31 is the same paper as reference 12, with another ID.
        + [work(30, "Similar"), work(31, "Reference 12")],
        [work(40, "Newer"), work(10, "Reference 10")],
    ]
    response = related(ada, arxiv_id="2001.00001")
    assert response.status_code == 200, response.text
    found = response.json()

    def titles(group):
        return [paper["title"] for paper in found[group]]

    assert found["title"] == "The center"
    assert titles("foundations") == [f"Reference {n}" for n in (16, 15, 14, 13, 12)]
    assert titles("references") == ["Reference 11", "Reference 10"]
    assert titles("cited_by") == ["Newer"]
    assert titles("similar") == ["Similar"]
    assert found["reference_count"] == 7
    assert web.requests[0]["filter"] == "ids.arxiv:2001.00001"
    assert web.requests[2]["filter"] == "cites:W1"
    assert len(web.requests) == 3
    related(ada, arxiv_id="2001.00001")
    assert len(web.requests) == 3


def test_related_to_a_paper_from_the_library(ada, web, new_user):
    paper_id = upload(ada, PDF, "The Center.pdf").json()["paper"]["id"]
    other = center([], []) | {"display_name": "The center of something else"}
    web.answers = [[other, center([], [])]]
    found = related(ada, paper_id=paper_id).json()
    assert (found["title"], found["reference_count"]) == ("The center", 0)
    assert web.requests[0]["filter"] == "title.search:The Center"
    assert related(new_user("bob"), paper_id=paper_id).status_code == 404


def test_related_problems(ada, web):
    assert related(ada, openalex_id="W5").json()["code"] == "UNKNOWN_PAPER"
    assert related(ada).status_code == 422
    assert related(ada, openalex_id="W5", arxiv_id="2001.00001").status_code == 422
    assert related(ada, openalex_id="W5|W6").status_code == 422
    assert related(ada, arxiv_id="2001.00001,cites:W1").status_code == 422
    assert related(ada, paper_id=uuid4()).status_code == 404

    web.answers = [[center(links(10), [])], [work(10, "Reference")], httpx2.Response(500)]
    found = related(ada, openalex_id="W1").json()
    assert (len(found["foundations"]), len(found["problems"])) == (1, 1)


def test_looking_for_a_copy_on_arxiv(ada, web):
    def look(title, author):
        request = {"title": title, "first_author": author}
        return ada.post("/api/v1/discovery/arxiv-copy", json=request).json()["arxiv_id"]

    web.entries = [
        entry("2001.00001", "Deep cats and dogs"),
        entry("2001.00002", "Deep cats", "Bob Bee"),
        entry("2001.00003", "Deep Cats", "Ada Lovelace"),
    ]
    assert look("Deep cats.", "A. Lovelace") == "2001.00003"
    assert look("Deep cats.", "Carl Cee") is None
    assert look('Deep" OR all:"x', "Ada Lovelace") is None
    assert [feed["search_query"] for feed in web.feeds] == ['ti:"Deep cats"', 'ti:"Deep OR all x"']


def test_only_for_signed_in_users(browser, web):
    assert search(browser).status_code == 401
    assert related(browser, openalex_id="W1").status_code == 401


# --- Small rules


@pytest.mark.parametrize(
    ("question", "words"),
    [
        ("Research papers about improving RAG retrieval?", ("improving", "RAG", "retrieval")),
        ('x" OR all:"self-attention', ("x", "all", "self-attention")),
        ("what is it", ("what", "is", "it")),
        ("...", ()),
    ],
)
def test_words(question, words):
    assert service.find_words(question) == words


def test_merge():
    one = FoundPaper("Editorial", ("openalex",), ("Ada A",))
    assert len(merge([one, FoundPaper("Editorial", ("openalex",), ("Bob B",))])) == 2
    assert len(merge([one, FoundPaper("EDITORIAL.", ("arxiv",), ("A. A",))])) == 1
    # The second one connects the first and the third.
    chain = [
        FoundPaper("X", ("arxiv",), arxiv_id="1"),
        FoundPaper("Y", ("openalex",), arxiv_id="1", doi="10/a"),
        FoundPaper("Z", ("openalex",), doi="10/A", citations=3),
    ]
    (joined,) = merge(chain)
    assert (joined.title, joined.doi, joined.citations) == ("X", "10/a", 3)


def test_arxiv_gets_one_question_at_a_time(monkeypatch):
    waits = []
    monkeypatch.setattr(arxiv, "PAUSE", 3)
    monkeypatch.setattr(arxiv, "_next_query", 0.0)
    monkeypatch.setattr(arxiv.time, "sleep", waits.append)
    monkeypatch.setattr(arxiv, "_get", lambda client, url: b"<feed/>")
    arxiv.fetch_feed({"id_list": "1"})
    arxiv.fetch_feed({"id_list": "2"})
    assert [round(wait) for wait in waits] == [3]
