"""Finds the code of the authors. No AI, so no invented links: a link must be in the paper or on
its arXiv page. GitHub then tells us if it exists. We never open or download the code itself."""

import json
import re
from collections.abc import Iterable, Iterator
from urllib.parse import urljoin, urlsplit

import httpx2

from app.concepts.terms import without_references
from app.core.errors import AppError
from app.discovery.sources import Cache
from app.guides.schemas import Repository
from app.papers import arxiv
from app.papers.models import Block
from app.search.context import Place, find_sections

MAX_REPOSITORIES = 4
MAX_BYTES = 200_000
API = "https://api.github.com"
OWNER = r"[A-Za-z\d](?:[A-Za-z\d-]{0,38})"
NAME = r"[A-Za-z\d._-]{1,100}"
# In a PDF, a link often continues on the next line: "github.com/ google-research/bert".
LINK = re.compile(rf"\bgithub\.com\s?/\s?({OWNER})\s?/\s?({NAME})", re.I)
FULL_NAME = re.compile(rf"{OWNER}/{NAME}")
NOT_OWNERS = {"about", "features", "marketplace", "orgs", "settings", "sponsors", "topics"}
# "Our code is available at", "We release the models", "Code: https://..."
CODE = r"(?:code|implementations?|models?|repository|toolkit|library)"
SHARED = r"(?:available|releas\w+|open[- ]?sourc\w+|publish\w*|provid\w+|found|shar\w+)"
OFFICIAL = re.compile(
    rf"\b{CODE}\b.{{0,100}}\b{SHARED}|\b{SHARED}\b.{{0,60}}\b{CODE}\b|\b(?:our|project) {CODE}\b"
    r"|\bcode\s*:",
    re.I,
)
SENTENCE_START = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")

cache = Cache()


def find_repositories(blocks: Iterable[Block], arxiv_id: str | None) -> list[Repository]:
    found: dict[str, Repository] = {}
    for repository in [*_find_in_paper(blocks), *_find_on_arxiv(arxiv_id)]:
        key = repository.name.lower()
        known = found.get(key)
        # The sentence that calls it the authors' code says more than a footnote.
        if known is None or (repository.is_official and not known.is_official):
            found[key] = repository
    first = sorted(found.values(), key=lambda repository: not repository.is_official)
    return [_ask_github(repository) for repository in first[:MAX_REPOSITORIES]]


def _find_in_paper(blocks: Iterable[Block]) -> Iterator[Repository]:
    """Not in the list of references: those links are other people's code."""
    blocks = list(blocks)
    sections = find_sections(blocks)
    for block in without_references(blocks):
        section = sections[block.position]
        place = Place(section=section, page=block.page, position=block.position)
        for text in (block.text, block.caption):
            for name, sentence in _find_links(text):
                yield Repository(
                    name=name,
                    url=f"https://github.com/{name}",
                    is_official=bool(OFFICIAL.search(sentence)),
                    found_in="paper",
                    quote=sentence[:300],
                    place=place,
                    state="unchecked",
                )


def _find_on_arxiv(arxiv_id: str | None) -> Iterator[Repository]:
    """The authors often add a link to the abstract or the comments of their page."""
    if not arxiv_id:
        return
    try:
        entry = arxiv.fetch_feed({"id_list": arxiv_id}).find(f"{arxiv.ATOM}entry")
    except AppError:
        return  # The links in the paper still help.
    if entry is None:
        return
    for field in (f"{arxiv.ATOM}summary", "{http://arxiv.org/schemas/atom}comment"):
        for name, sentence in _find_links(entry.findtext(field) or ""):
            yield Repository(
                name=name,
                url=f"https://github.com/{name}",
                is_official=bool(OFFICIAL.search(sentence)),
                found_in="arxiv",
                quote=sentence[:300],
                place=None,
                state="unchecked",
            )


def _find_links(text: str) -> Iterator[tuple[str, str]]:
    """Names like "google-research/bert", with the sentence around them."""
    text = " ".join(text.split())
    for match in LINK.finditer(text):
        owner, name = match[1], re.sub(r"(?:\.git)?[.,;:]*$", "", match[2])
        if not name.strip(".-_") or owner.lower() in NOT_OWNERS:
            continue
        starts = [m.end() for m in SENTENCE_START.finditer(text, 0, match.start())]
        after = SENTENCE_START.search(text, match.end())
        sentence = text[starts[-1] if starts else 0 : after.start() if after else len(text)]
        yield f"{owner}/{name}", sentence[-300:]


# --- GitHub


def new_client() -> httpx2.Client:
    """Tests replace this, so they never use the real service."""
    headers = {"User-Agent": "PaperLensAI/0.1", "Accept": "application/vnd.github+json"}
    return httpx2.Client(timeout=8, headers=headers)


def _ask_github(repository: Repository) -> Repository:
    """Without an account, GitHub answers 60 questions per hour. So answers are kept for a day."""
    try:
        details = cache.get((repository.name.lower(),), lambda: _load(repository.name))
    except (httpx2.HTTPError, ValueError, LookupError, TypeError, AttributeError):
        return repository
    return repository.model_copy(update=details)


def _load(name: str) -> dict:
    url = f"{API}/repos/{name}"
    with new_client() as client:
        for _ in range(3):
            address = urlsplit(url)
            if (address.scheme, address.netloc) != ("https", "api.github.com"):
                raise ValueError("GitHub sent us to another website")
            with client.stream("GET", url, follow_redirects=False) as response:
                if response.is_redirect:  # The repository has a new name.
                    url = urljoin(url, response.headers["location"])
                    continue
                if response.status_code == 404:
                    return {"state": "missing"}
                if response.status_code != 200:
                    raise ValueError("GitHub did not answer")
                content = bytearray()
                for chunk in response.iter_bytes():
                    content += chunk
                    if len(content) > MAX_BYTES:
                        raise ValueError("This answer is too long")
            return _read(json.loads(content))
    raise ValueError("Too many redirects")


def _read(data: dict) -> dict:
    name = data["full_name"]
    if not FULL_NAME.fullmatch(name):
        raise ValueError("Not a name of a repository")
    license_name = (data.get("license") or {}).get("spdx_id") or ""
    return {
        "name": name,
        "url": f"https://github.com/{name}",
        "state": "found",
        "description": " ".join((data.get("description") or "").split())[:300],
        "stars": int(data["stargazers_count"]),
        "license": "" if license_name == "NOASSERTION" else license_name[:40],
        "is_archived": bool(data.get("archived")),
    }
