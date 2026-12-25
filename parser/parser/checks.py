"""Quick checks that decide whether a PDF can be read at all."""

import unicodedata

import pypdfium2 as pdfium

from parser.common import MAX_BYTES, MAX_PAGES, Rejected

MIN_CHARACTERS_PER_PAGE = 50
MIN_READABLE_SHARE = 0.85


def check(pdf: bytes) -> dict:
    if not pdf.startswith(b"%PDF-") or len(pdf) > MAX_BYTES:
        raise Rejected("NOT_A_PDF")
    try:
        document = pdfium.PdfDocument(pdf)
    except pdfium.PdfiumError as error:
        raise Rejected("ENCRYPTED" if "password" in str(error).lower() else "DAMAGED") from None

    pages = len(document)
    if pages == 0:
        raise Rejected("DAMAGED")
    if pages > MAX_PAGES:
        raise Rejected("TOO_MANY_PAGES")

    try:
        text = "".join(page.get_textpage().get_text_range() for page in document)
    except pdfium.PdfiumError:
        raise Rejected("DAMAGED") from None

    characters = [c for c in text if not c.isspace()]
    if len(characters) < MIN_CHARACTERS_PER_PAGE * min(pages, 4):
        raise Rejected("NO_TEXT")  # Usually a scan: pictures of pages.
    readable = sum(_is_readable(c) for c in characters)
    if readable / len(characters) < MIN_READABLE_SHARE:
        raise Rejected("GARBLED_TEXT")
    return {"page_count": pages}


def _is_readable(character: str) -> bool:
    # Broken fonts give private, unassigned or control characters instead of letters.
    broken = unicodedata.category(character) in ("Co", "Cn", "Cc", "Cs")
    return not broken and character != "\ufffd"
