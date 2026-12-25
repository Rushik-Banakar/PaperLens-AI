"""What the user reads when a paper could not be processed completely."""

MESSAGES = {
    "NOT_A_PDF": "This file is not a PDF.",
    "DAMAGED": "This PDF is damaged and cannot be opened.",
    "ENCRYPTED": "This PDF is protected with a password. Upload a version without one.",
    "TOO_MANY_PAGES": "This PDF has more than 50 pages, which is the limit.",
    "NO_TEXT": "This PDF has no selectable text. Scanned pages are not supported yet.",
    "GARBLED_TEXT": "The text in this PDF is stored in a way that cannot be read correctly.",
    "PARSER_FAILED": "Something went wrong while reading this PDF. You can try again.",
    "BASIC_LAYOUT": (
        "Only the plain text could be read. Tables, figures and equations may be missing. "
        "You can try again."
    ),
}

# Trying again only helps when the PDF itself is not the problem.
WORTH_RETRYING = {"PARSER_FAILED", "BASIC_LAYOUT"}


def can_retry(status: str, problem: str | None) -> bool:
    return status == "canceled" or (status in ("failed", "partial") and problem in WORTH_RETRYING)
