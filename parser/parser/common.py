"""Things every part of the parser uses."""

import re
import unicodedata

MAX_PAGES = 50
MAX_BYTES = 25 * 1024 * 1024
MAX_BLOCK_CHARACTERS = 50_000


class Rejected(Exception):
    """The PDF cannot be used. The code says why."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def clean(text: str) -> str:
    """Make text safe to store: one Unicode form, single spaces, no control characters."""
    text = unicodedata.normalize("NFC", text)
    text = "".join(c for c in text if c == "\n" or unicodedata.category(c) not in ("Cc", "Cs"))
    text = re.sub(r"[^\S\n]+", " ", text)
    return text.strip()[:MAX_BLOCK_CHARACTERS]


def heading_level(text: str) -> int:
    """'3 Model' is level 1, '3.2 Attention' is level 2, and so on."""
    number = re.match(r"([A-Z]|\d+)((?:\.\d+)*)\.?\s", text)
    return min(1 + number[2].count("."), 4) if number else 1
