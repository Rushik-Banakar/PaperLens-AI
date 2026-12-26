"""Search arXiv and OpenAlex. Both are free and need no key, so nothing here can cost money.

Without a key, OpenAlex allows about 100 searches per day for this computer. Looking up single
papers and lists of papers costs almost nothing of that.
"""

import re
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, TypeVar
from urllib.parse import urlsplit
from xml.etree import ElementTree

import httpx2

from app.core.errors import AppError
from app.discovery.papers import FoundPaper, simplify
from app.papers import arxiv

Domain = Literal["all", "learning", "language", "vision", "retrieval"]
Result = TypeVar("Result")

PAGE_SIZE = 15  # Per source.
OPENALEX = "https://api.openalex.org/works"
# Never more than we need: the full records are very large.
FIELDS = (
    "id,display_name,publication_year,authorships,primary_location,best_oa_location,"
    "open_access,cited_by_count,ids,doi,abstract_inverted_index"
)
ARXIV_FIELDS = "{http://arxiv.org/schemas/atom}"
ARXIV_DOI = "10.48550/arxiv."
CATEGORIES = {
    "learning": ("cs.LG", "cs.AI", "cs.NE", "stat.ML"),
    "language": ("cs.CL",),
    "vision": ("cs.CV",),
    "retrieval": ("cs.IR",),
}
# How OpenAlex names the same areas: subfields such as "Computer Vision", or topics.
AREAS = {
    "learning": "primary_topic.subfield.id:1702",
    "language": "primary_topic.id:T10028|T10181",
    "vision": "primary_topic.subfield.id:1707",
    "retrieval": "primary_topic.subfield.id:1710",
}


@dataclass(frozen=True)
class Query:
    words: tuple[str, ...]
    domain: Domain = "all"
    year_from: int | None = None
    year_to: int | None = None
    only_open: bool = False
    page: int = 1


@dataclass(frozen=True)
class Page:
    papers: list[FoundPaper]
    has_more: bool


@dataclass(frozen=True)
class Work:
    """A paper in OpenAlex, with the IDs of the papers around it."""

    openalex_id: str
    title: str
    references: list[str]
    related: list[str]


class Cache:
    """Remembers public search results for a day, to protect the free limits.

    It is only in memory, so searches are never written down.
    """

    SECONDS = 24 * 3600
    SIZE = 300

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._items: OrderedDict[tuple, tuple[float, Any]] = OrderedDict()

    def get(self, key: tuple, load: Callable[[], Result]) -> Result:
        with self._lock:
            saved = self._items.get(key)
            if saved and saved[0] > time.monotonic():
                return saved[1]
        value = load()  # If this fails, nothing is saved.
        with self._lock:
            self._items[key] = (time.monotonic() + self.SECONDS, value)
            self._items.move_to_end(key)
            while len(self._items) > self.SIZE:
                self._items.popitem(last=False)
        return value

    def clear(self) -> None:
        with self._lock:
            self._items.clear()


cache = Cache()


# --- arXiv


def search_arxiv(query: Query) -> Page:
    return cache.get(("arxiv", query), lambda: _search_arxiv(query))


def _search_arxiv(query: Query) -> Page:
    parts = ["(" + " OR ".join(f'all:"{word}"' for word in query.words) + ")"]
    if query.domain != "all":
        categories = (f"cat:{category}" for category in CATEGORIES[query.domain])
        parts.append("(" + " OR ".join(categories) + ")")
    if query.year_from or query.year_to:
        first, last = query.year_from or 1991, query.year_to or 2100
        parts.append(f"submittedDate:[{first}01010000 TO {last}12312359]")
    feed = arxiv.fetch_feed(
        {
            "search_query": " AND ".join(parts),
            "sortBy": "relevance",
            "start": (query.page - 1) * PAGE_SIZE,
            "max_results": PAGE_SIZE,
        }
    )
    entries = list(feed.iterfind(f"{arxiv.ATOM}entry"))
    papers = [paper for entry in entries if (paper := _read_entry(entry))]
    return Page(papers, has_more=len(entries) == PAGE_SIZE)


def find_on_arxiv(title: str) -> list[FoundPaper]:
    """Papers with this title. OpenAlex does not always know that a paper is also on arXiv."""
    words = " ".join(re.findall(r"[^\W_]+", title)[:30])

    def load() -> list[FoundPaper]:
        feed = arxiv.fetch_feed({"search_query": f'ti:"{words}"', "max_results": 5})
        papers = [_read_entry(entry) for entry in feed.iterfind(f"{arxiv.ATOM}entry")]
        return [paper for paper in papers if paper and simplify(paper.title) == simplify(title)]

    return cache.get(("title", words), load)


def _read_entry(entry: ElementTree.Element) -> FoundPaper | None:
    def text(name: str) -> str:
        return " ".join((entry.findtext(name) or "").split())

    match = arxiv.LINK.fullmatch(text(f"{arxiv.ATOM}id"))
    title = text(f"{arxiv.ATOM}title")
    if not match or not title:
        return None
    names = entry.iterfind(f"{arxiv.ATOM}author/{arxiv.ATOM}name")
    year = text(f"{arxiv.ATOM}published")[:4]
    return FoundPaper(
        title=title,
        sources=("arxiv",),
        authors=tuple(" ".join((name.text or "").split()) for name in names),
        year=int(year) if year.isdecimal() else None,
        abstract=text(f"{arxiv.ATOM}summary"),
        venue=text(f"{ARXIV_FIELDS}journal_ref")[:200],
        arxiv_id=match["id"],
        doi=text(f"{ARXIV_FIELDS}doi") or None,
        is_open=True,
        link=f"https://arxiv.org/abs/{match['id']}",
    )


# --- OpenAlex


def search_openalex(query: Query) -> Page:
    return cache.get(("openalex", query), lambda: _search_openalex(query))


def _search_openalex(query: Query) -> Page:
    filters = ["is_retracted:false", "has_abstract:true"]
    if query.domain != "all":
        filters.append(AREAS[query.domain])
    if query.year_from or query.year_to:
        filters.append(f"publication_year:{query.year_from or 1900}-{query.year_to or 2100}")
    if query.only_open:
        filters.append("open_access.is_oa:true")
    works = _list_works(
        {
            "search": " ".join(query.words),
            "filter": ",".join(filters),
            "page": query.page,
            "per-page": PAGE_SIZE,
        }
    )
    return Page(_read_works(works), has_more=len(works) == PAGE_SIZE)


def find_work(*, openalex_id: str = "", arxiv_id: str = "", title: str = "") -> Work | None:
    """By ID if there is one. By title only if OpenAlex has a paper with exactly this title."""

    def load() -> Work | None:
        fields = {"select": "id,display_name,referenced_works,related_works", "per-page": 5}
        if openalex_id:
            found = _list_works({"filter": f"openalex:{openalex_id}"} | fields)
        elif arxiv_id:
            found = _list_works({"filter": f"ids.arxiv:{arxiv_id}"} | fields)
        else:
            words = " ".join(re.findall(r"[^\W_]+", title)[:30])
            found = _list_works({"filter": f"title.search:{words}"} | fields) if words else []
            found = [w for w in found if simplify(w.get("display_name") or "") == simplify(title)]
        if not found:
            return None
        # Sometimes a paper is there twice, and only one of them has the references.
        work = max(found, key=lambda work: len(work.get("referenced_works") or []))
        return Work(
            openalex_id=_short_id(work["id"]),
            title=work.get("display_name") or "",
            references=[_short_id(link) for link in work.get("referenced_works") or []],
            related=[_short_id(link) for link in work.get("related_works") or []],
        )

    return cache.get(("work", openalex_id, arxiv_id, title), load)


def get_works(openalex_ids: list[str]) -> list[FoundPaper]:
    """At most 100."""
    ids = tuple(openalex_ids[:100])
    if not ids:
        return []
    params = {"filter": "openalex:" + "|".join(ids), "per-page": 100}
    return cache.get(("works", ids), lambda: _read_works(_list_works(params)))


def find_citing(openalex_id: str, limit: int) -> list[FoundPaper]:
    """The papers that cite this one. The most cited first."""
    params = {
        "filter": f"cites:{openalex_id}",
        "sort": "cited_by_count:desc",
        "per-page": limit,
    }
    return cache.get(("citing", openalex_id), lambda: _read_works(_list_works(params)))


def new_client() -> httpx2.Client:
    """Tests replace this, so they never use the real service."""
    return httpx2.Client(timeout=12, headers={"User-Agent": "PaperLensAI/0.1"})


def _list_works(params: dict[str, Any]) -> list[dict]:
    try:
        with new_client() as client:
            response = client.get(OPENALEX, params={"select": FIELDS} | params)
        if response.status_code == 429:
            raise AppError(
                503, "OPENALEX_LIMIT", "OpenAlex allows no more free requests now. Try again later."
            )
        if response.status_code != 200:
            raise _unavailable()
        return [work for work in response.json()["results"] if work.get("id")]
    except (httpx2.HTTPError, ValueError, LookupError, TypeError, AttributeError):
        raise _unavailable() from None


def _unavailable() -> AppError:
    return AppError(503, "OPENALEX_UNAVAILABLE", "OpenAlex did not answer. Try again soon.")


def _read_works(works: list[dict]) -> list[FoundPaper]:
    return [_read_work(work) for work in works if work.get("display_name")]


def _read_work(work: dict) -> FoundPaper:
    location = work.get("primary_location") or {}
    free_location = work.get("best_oa_location") or {}
    names = [
        ((entry.get("author") or {}).get("display_name") or "").strip()
        for entry in work.get("authorships") or []
    ]
    openalex_id = _short_id(work["id"])
    doi = (work.get("doi") or "").removeprefix("https://doi.org/") or None
    arxiv_link = arxiv.LINK.fullmatch((work.get("ids") or {}).get("arxiv") or "")
    arxiv_id = arxiv_link["id"] if arxiv_link else None
    if doi and doi.lower().startswith(ARXIV_DOI):
        arxiv_id = arxiv_id or doi[len(ARXIV_DOI) :]
    links = [
        f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else None,
        free_location.get("landing_page_url"),
        work.get("doi"),
        location.get("landing_page_url"),
    ]
    return FoundPaper(
        title=_clean(work["display_name"])[:500],
        sources=("openalex",),
        authors=tuple(name for name in names if name),
        year=work.get("publication_year"),
        abstract=_read_abstract(work.get("abstract_inverted_index")),
        venue=((location.get("source") or {}).get("display_name") or "")[:200],
        arxiv_id=arxiv_id,
        doi=doi,
        openalex_id=openalex_id,
        citations=work.get("cited_by_count"),
        is_open=bool(arxiv_id or (work.get("open_access") or {}).get("is_oa")),
        link=next(filter(_is_safe, links), f"https://openalex.org/{openalex_id}"),
    )


def _read_abstract(index: dict[str, list[int]] | None) -> str:
    """OpenAlex lists the words of an abstract with their positions."""
    words = [(place, word) for word, places in (index or {}).items() for place in places]
    text = _clean(" ".join(word for _, word in sorted(words)))
    return re.sub(r"^abstract[:.\s]+", "", text, flags=re.I)[:5000]


def _clean(text: str) -> str:
    """Some publishers leave HTML tags such as <i> in their titles."""
    return " ".join(re.sub(r"</?[a-zA-Z][^<>]{0,100}>", "", text).split())


def _short_id(link: str) -> str:
    return link.rsplit("/", 1)[-1]


def _is_safe(link: str | None) -> bool:
    """Links come from other people's data: no "javascript:" or similar."""
    try:
        address = urlsplit(link or "")
    except ValueError:
        return False
    return address.scheme in ("http", "https") and bool(address.hostname)
