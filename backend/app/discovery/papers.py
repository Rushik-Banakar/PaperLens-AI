"""One form for papers from all sources, and the rules for finding duplicates."""

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class FoundPaper:
    title: str
    sources: tuple[str, ...]  # "arxiv", "openalex"
    authors: tuple[str, ...] = ()
    year: int | None = None
    abstract: str = ""
    venue: str = ""
    arxiv_id: str | None = None  # Without a version.
    doi: str | None = None
    openalex_id: str | None = None
    citations: int | None = None  # None if no source tells.
    is_open: bool = False  # Free to read somewhere.
    link: str = ""


def merge(papers: Iterable[FoundPaper]) -> list[FoundPaper]:
    """Joins the same paper from several sources. Keeps the order of the first ones."""
    merged: list[FoundPaper] = []
    where: dict[tuple, int] = {}
    for paper in papers:
        index = next((where[key] for key in _keys(paper) if key in where), None)
        if index is None:
            index = len(merged)
            merged.append(paper)
        else:
            merged[index] = _join(merged[index], paper)
        for key in _keys(merged[index]):
            where.setdefault(key, index)
    return merged


def simplify(title: str) -> str:
    """The same for "Attention Is All You Need" and "Attention is all you need."."""
    text = unicodedata.normalize("NFKD", title).lower()
    return "".join(re.findall(r"[^\W_]+", text))


def _keys(paper: FoundPaper) -> list[tuple]:
    keys = [
        ("arxiv", paper.arxiv_id),
        ("doi", paper.doi and paper.doi.lower()),
        ("openalex", paper.openalex_id),
    ]
    if paper.authors:
        # Short titles like "Editorial" are used many times, so the first author must match too.
        # Sources disagree about first names: "N. Shazeer" and "Noam Shazeer".
        surname = simplify(paper.authors[0].split(" ")[-1])
        keys.append(("title", simplify(paper.title), surname))
    return [key for key in keys if key[1]]


def _join(one: FoundPaper, other: FoundPaper) -> FoundPaper:
    if "arxiv" in other.sources and "arxiv" not in one.sources:
        one, other = other, one  # The texts from arXiv are complete and clean.
    years = [year for year in (one.year, other.year) if year]
    counts = [count for count in (one.citations, other.citations) if count is not None]
    arxiv_id = one.arxiv_id or other.arxiv_id
    return replace(
        one,
        sources=tuple(dict.fromkeys(one.sources + other.sources)),
        authors=one.authors or other.authors,
        year=min(years, default=None),
        abstract=one.abstract or other.abstract,
        venue=one.venue or other.venue,
        arxiv_id=arxiv_id,
        doi=one.doi or other.doi,
        openalex_id=one.openalex_id or other.openalex_id,
        citations=max(counts, default=None),
        is_open=one.is_open or other.is_open,
        link=f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else one.link or other.link,
    )
