"""Find new papers: by words, or around a paper. Uses no AI service.

Every paper here comes from a real record of arXiv or OpenAlex. The order of the search results
comes from a small model on our own computer.
"""

import math
import re
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select

from app.core.errors import AppError
from app.discovery import sources
from app.discovery.papers import FoundPaper, merge, simplify
from app.discovery.sources import Domain, Page, Query
from app.infrastructure.database import owner_session
from app.papers.models import Paper
from app.papers.service import get_paper
from app.search import local_models

SEARCHES = {"arxiv": sources.search_arxiv, "openalex": sources.search_openalex}
NAMES = {"arxiv": "arXiv", "openalex": "OpenAlex"}
MAX_WORDS = 12
MAX_PAGE = 5
RATING_SECONDS = 6
MAX_WAIT = 10  # Seconds for the rating, with the time to load the model.
CITATION_BONUS = 0.7  # For each zero: 1,000 citations add 2.1 to the score.
FOUNDATIONS = 5
REFERENCES = 20
OTHERS = 10
_rater = ThreadPoolExecutor(1)
# Words that say how someone asks, not what the paper is about.
FILLER = frozenset(
    """a about an and any are as at best by can could do does find for from give good how i in into
    is it its latest me more most new of on or paper papers please recent research show some studies
    study that the their there these this to topic using want was what when where which who why
    will with work works would you""".split()
)


@dataclass(frozen=True)
class SearchResult:
    papers: list[FoundPaper]
    problems: list[str]  # About sources that did not answer.
    has_more: bool


@dataclass(frozen=True)
class Related:
    title: str
    foundations: list[FoundPaper]  # Its most cited references.
    references: list[FoundPaper]  # The other references.
    cited_by: list[FoundPaper]
    similar: list[FoundPaper]  # No known citation between them.
    reference_count: int
    problems: list[str]


def search(
    question: str,
    domain: Domain,
    source: str | None,
    year_from: int | None,
    year_to: int | None,
    only_open: bool,
    page: int,
) -> SearchResult:
    words = find_words(question)
    if not words:
        raise AppError(422, "NO_WORDS", "Enter a topic, a method or a title to search for.")
    query = Query(words, domain, year_from, year_to, only_open, page)
    names = [source] if source else list(SEARCHES)
    with ThreadPoolExecutor(len(names)) as pool:
        answers = list(pool.map(lambda name: _try(name, query), names))

    pages = [answer for answer in answers if isinstance(answer, Page)]
    problems = [answer for answer in answers if isinstance(answer, str)]
    if not pages:
        raise AppError(503, "SOURCES_UNAVAILABLE", " ".join(problems))
    return SearchResult(
        papers=_sort(question, _mix([page.papers for page in pages])),
        problems=problems,
        has_more=page < MAX_PAGE and any(page.has_more for page in pages),
    )


def find_related(
    user_id: UUID, paper_id: UUID | None, openalex_id: str | None, arxiv_id: str | None
) -> Related:
    """At most three requests: the paper, its references and similar papers, and who cites it."""
    if paper_id:
        paper = get_paper(user_id, paper_id)
        name = {"arxiv_id": paper.arxiv_id.split("v")[0]} if paper.arxiv_id else {}
        work = sources.find_work(**name or {"title": paper.title})
    else:
        work = sources.find_work(openalex_id=openalex_id or "", arxiv_id=arxiv_id or "")
    if work is None:
        raise AppError(
            404,
            "UNKNOWN_PAPER",
            "OpenAlex does not know this paper, so its references cannot be shown. "
            "You can search for its topic instead.",
        )

    problems = []
    try:
        around = sources.get_works(work.related + work.references)
    except AppError as error:
        around, problems = [], [error.message]
    try:
        citing = sources.find_citing(work.openalex_id, OTHERS)
    except AppError as error:
        citing, problems = [], [error.message]
    ids = set(work.references)
    references = merge(_by_citations([paper for paper in around if paper.openalex_id in ids]))
    # The same paper can be there under several IDs, so compare after joining them.
    cited_by = merge([*references, *citing])[len(references) :]
    known = [*references, *cited_by]
    similar = [paper for paper in around if paper.openalex_id not in ids]
    return Related(
        title=work.title,
        foundations=references[:FOUNDATIONS],
        references=references[FOUNDATIONS : FOUNDATIONS + REFERENCES],
        cited_by=cited_by,
        similar=merge([*known, *similar])[len(known) :][:OTHERS],
        reference_count=len(ids),
        problems=problems,
    )


def find_arxiv_id(title: str, first_author: str) -> str | None:
    """Only if arXiv has exactly this paper, with the same title and first author."""
    wanted = FoundPaper(title, (), (first_author,))
    for paper in sources.find_on_arxiv(title):
        if len(merge([wanted, paper])) == 1:
            return paper.arxiv_id
    return None


def find_in_library(user_id: UUID, papers: list[FoundPaper]) -> list[UUID | None]:
    """The user's own copy of each paper, if there is one."""
    with owner_session(user_id) as db:
        rows = db.execute(
            select(Paper.id, Paper.arxiv_id, Paper.title).where(Paper.owner_id == user_id)
        ).all()
    by_arxiv = {row.arxiv_id.split("v")[0]: row.id for row in rows if row.arxiv_id}
    by_title = {simplify(row.title): row.id for row in rows if len(simplify(row.title)) > 15}
    return [by_arxiv.get(p.arxiv_id) or by_title.get(simplify(p.title)) for p in papers]


def find_words(question: str) -> tuple[str, ...]:
    """ "Research papers about improving RAG?" -> improving, RAG"""
    words = re.findall(r"[^\W_]+(?:-[^\W_]+)*", question)
    useful = [word for word in words if word.lower() not in FILLER]
    return tuple(dict.fromkeys(useful or words))[:MAX_WORDS]


def find_reason(question: str, abstract: str) -> str:
    """The sentence of the abstract that has the most words of the search."""
    wanted = {_stem(word) for word in find_words(question)}
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", abstract)
    if len(sentences) < 2:
        return ""
    counts = [len(wanted & set(map(_stem, re.findall(r"[^\W_]+", s)))) for s in sentences]
    best = max(counts)
    return sentences[counts.index(best)][:400] if best else ""


def _stem(word: str) -> str:
    """Roughly: "improves", "improving" and "improve" are the same word."""
    word = word.lower()
    return re.sub(r"(?:ing|ed|es|e|s)$", "", word) if len(word) > 4 else word


def _try(name: str, query: Query) -> Page | str:
    try:
        return SEARCHES[name](query)
    except AppError as error:
        if error.code == "OPENALEX_LIMIT":
            return error.message
        return f"{NAMES[name]} did not answer."


def _mix(lists: list[list[FoundPaper]]) -> list[FoundPaper]:
    """The best of each source first, without duplicates."""
    longest = max(map(len, lists), default=0)
    return merge(papers[i] for i in range(longest) for papers in lists if i < len(papers))


def _sort(question: str, papers: list[FoundPaper]) -> list[FoundPaper]:
    if len(papers) < 2:
        return papers
    texts = [f"{paper.title}\n{paper.abstract[:1000]}" for paper in papers]
    try:
        rating = _rater.submit(local_models.rate, question, texts, RATING_SECONDS)
        scores = rating.result(timeout=MAX_WAIT)
    except TimeoutError:
        scores = None
    if scores is None:  # The computer is too busy: keep the order of the sources.
        return papers
    wanted = simplify(question)

    def value(index: int) -> float:
        """Between -11 and 11, with a bonus for the exact title and for well-known papers."""
        paper = papers[index]
        exact = 5 if simplify(paper.title) == wanted else 0
        return scores[index] + exact + CITATION_BONUS * math.log10(1 + (paper.citations or 0))

    return [papers[index] for index in sorted(range(len(papers)), key=value, reverse=True)]


def _by_citations(papers: list[FoundPaper]) -> list[FoundPaper]:
    return sorted(papers, key=lambda paper: -(paper.citations or 0))
