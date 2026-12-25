"""The backup reader: plain text with simple rules, for when the main reader fails.

It uses little memory and no models, but it does not find tables, figures or equations.
"""

import io
import re
from collections import Counter

import pdfplumber

from parser.common import clean, heading_level

HEADING = re.compile(
    r"(\d+(\.\d+)*\.?\s+[A-Z].{0,80}|Abstract|References|Acknowledge?ments?|Appendix.{0,60})$"
)


def read_basic(pdf: bytes) -> list[dict]:
    blocks = []
    with pdfplumber.open(io.BytesIO(pdf)) as document:
        for number, page in enumerate(document.pages, start=1):
            for column in _columns(page):
                blocks += _read_column(column, number)
            page.close()  # Free the memory of this page.
    return blocks


def _columns(page) -> list:
    """Split a two-column page, so that lines are not read across both columns."""
    left, top, right, bottom = page.bbox
    middle = (left + right) / 2
    words = page.extract_words(x_tolerance=1.5)
    crossing = sum(word["x0"] < middle < word["x1"] for word in words)
    on_the_left = sum(word["x1"] <= middle for word in words)
    both_sides_used = 0.2 < on_the_left / max(len(words), 1) < 0.8
    if len(words) < 100 or not both_sides_used or crossing / len(words) > 0.01:
        return [page]
    return [page.crop((left, top, middle, bottom)), page.crop((middle, top, right, bottom))]


def _read_column(column, page_number: int) -> list[dict]:
    lines = column.extract_text_lines(x_tolerance=1.5, return_chars=False)
    if not lines:
        return []
    pairs = list(zip(lines, lines[1:], strict=False))
    gaps = [round(line["top"] - before["top"]) for before, line in pairs]
    usual_gap = Counter(gap for gap in gaps if gap > 0).most_common(1)
    limit = usual_gap[0][0] * 1.4 if usual_gap else 0

    paragraphs = [[lines[0]["text"]]]
    for (before, line), gap in zip(pairs, gaps, strict=True):
        new_place = gap > limit or gap < 0
        if new_place or HEADING.match(line["text"]) or HEADING.match(before["text"]):
            paragraphs.append([])
        paragraphs[-1].append(line["text"])

    blocks = []
    for paragraph in paragraphs:
        text = clean(" ".join(paragraph))
        if not text or text == str(page_number):
            continue
        is_heading = bool(HEADING.match(text))
        blocks.append(
            {
                "kind": "heading" if is_heading else "paragraph",
                "level": heading_level(text) if is_heading else None,
                "text": text,
                "caption": "",
                "page": page_number,
                "picture": None,
            }
        )
    return blocks
