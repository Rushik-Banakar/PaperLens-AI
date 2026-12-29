"""Download a paper and its details from arXiv.

The user's text is never used as an address. We only take the paper ID out of it and
build the address ourselves, so nobody can make the server open other websites.
"""

import re
import threading
import time
from dataclasses import dataclass
from urllib.parse import urlencode, urljoin, urlsplit
from xml.etree import ElementTree

import httpx2

from app.core.errors import AppError

MAX_BYTES = 25 * 1024 * 1024
MAX_SECONDS = 45
ALLOWED_HOSTS = {"arxiv.org", "www.arxiv.org", "export.arxiv.org"}
WEB_VERSIONS = "https://arxiv.org/html/"

# New IDs look like 1706.03762v7, old ones like cs/0112017 or math.GT/0309136.
PAPER_ID = r"(?P<id>\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?P<version>v\d{1,3})?"
LINK = re.compile(
    rf"(?:https?://)?(?:www\.|export\.)?arxiv\.org/(?:abs|pdf|html)/{PAPER_ID}(?:\.pdf)?/?"
    r"(?:[?#].*)?"
)
PLAIN = re.compile(rf"(?:arxiv:\s*)?{PAPER_ID}", re.IGNORECASE)
# arXiv asks for one search at a time and three seconds between them.
PAUSE = 3
_query_lock = threading.Lock()
_next_query = 0.0
ATOM = "{http://www.w3.org/2005/Atom}"


@dataclass(frozen=True)
class ArxivPaper:
    arxiv_id: str
    pdf: bytes
    title: str | None
    authors: list[str]


@dataclass(frozen=True)
class Abstract:
    arxiv_id: str
    title: str
    text: str


def read_arxiv_id(text: str) -> str:
    match = LINK.fullmatch(text.strip()) or PLAIN.fullmatch(text.strip())
    if match is None:
        raise AppError(422, "INVALID_ARXIV", "Enter an arXiv link or ID, for example 1706.03762.")
    return match["id"] + (match["version"] or "").lower()


def download(arxiv_id: str) -> ArxivPaper:
    try:
        with new_client() as client:
            pdf = _get(client, f"https://arxiv.org/pdf/{arxiv_id}")
    except httpx2.HTTPError:
        raise _unavailable() from None
    return ArxivPaper(arxiv_id, pdf, *get_details(arxiv_id))


def download_web_version(arxiv_id: str) -> bytes | None:
    """The page that arXiv makes from the authors' LaTeX files. Many papers have none."""
    try:
        with new_client() as client:
            return _get(client, f"{WEB_VERSIONS}{arxiv_id}")
    except httpx2.HTTPError:
        raise _unavailable() from None
    except AppError as error:
        if error.code == "ARXIV_NOT_FOUND":
            return None
        raise


def download_picture(client: httpx2.Client, arxiv_id: str, address: str) -> bytes | None:
    """A picture from a web version. The address comes from the page, so it is checked."""
    try:
        url = urljoin(f"{WEB_VERSIONS}{arxiv_id}", address)
        if not url.startswith(WEB_VERSIONS):
            return None
        return _get(client, url)
    except (httpx2.HTTPError, httpx2.InvalidURL, ValueError, AppError):
        return None


def search(terms: list[str], limit: int) -> list[Abstract]:
    """Papers about all of these terms. Only the terms are sent, never the user's question."""
    words = [" ".join(re.findall(r"[^\W_]+", term)) for term in terms]
    query = {
        "search_query": " AND ".join(f'all:"{word}"' for word in words if word),
        "sortBy": "relevance",
        "max_results": limit,
    }
    found = []
    for entry in fetch_feed(query).iterfind(f"{ATOM}entry"):
        title = " ".join((entry.findtext(f"{ATOM}title") or "").split())
        summary = " ".join((entry.findtext(f"{ATOM}summary") or "").split())
        match = LINK.fullmatch((entry.findtext(f"{ATOM}id") or "").strip())
        if match and title and summary:
            found.append(Abstract(match["id"], title, summary))
    return found


def fetch_feed(query: dict[str, str | int], timeout: float = 8) -> ElementTree.Element:
    """Ask the arXiv search. Waits for its turn, because arXiv blocks impatient programs."""
    global _next_query
    if not _query_lock.acquire(timeout=10):
        raise _unavailable()
    try:
        wait = _next_query - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        with new_client(timeout) as client:
            feed = _get(client, f"https://export.arxiv.org/api/query?{urlencode(query)}")
        return ElementTree.fromstring(feed)
    except (httpx2.HTTPError, ElementTree.ParseError):
        raise _unavailable() from None
    finally:
        _next_query = time.monotonic() + PAUSE
        _query_lock.release()


def new_client(timeout: float = 15) -> httpx2.Client:
    return httpx2.Client(timeout=timeout, headers={"User-Agent": "PaperLensAI/0.1"})


def _get(client: httpx2.Client, url: str) -> bytes:
    deadline = time.monotonic() + MAX_SECONDS
    for _ in range(4):
        address = urlsplit(url)
        if address.scheme != "https" or address.hostname not in ALLOWED_HOSTS or address.port:
            raise _unavailable()
        # Follow redirects ourselves, to check every address before opening it.
        with client.stream("GET", url, follow_redirects=False) as response:
            if response.is_redirect:
                url = urljoin(url, response.headers["location"])
                continue
            if response.status_code == 404:
                raise AppError(404, "ARXIV_NOT_FOUND", "arXiv has no paper with this ID.")
            if response.status_code != 200:
                raise _unavailable()
            content = bytearray()
            for chunk in response.iter_bytes():
                content += chunk
                if len(content) > MAX_BYTES:
                    raise AppError(413, "FILE_TOO_LARGE", "This PDF is larger than 25 MB.")
                if time.monotonic() > deadline:
                    raise _unavailable()
            return bytes(content)
    raise _unavailable()


def get_details(arxiv_id: str) -> tuple[str | None, list[str]]:
    """The title and authors are nice to have, so a problem here does not stop the import."""
    try:
        entry = fetch_feed({"id_list": arxiv_id}, timeout=15).find(f"{ATOM}entry")
        title = " ".join(entry.findtext(f"{ATOM}title").split())
        names = [name.text.strip() for name in entry.iterfind(f"{ATOM}author/{ATOM}name")]
    except (AppError, AttributeError):
        return None, []
    return title or None, names


def _unavailable() -> AppError:
    return AppError(
        503, "ARXIV_UNAVAILABLE", "The paper could not be downloaded from arXiv. Try again soon."
    )
