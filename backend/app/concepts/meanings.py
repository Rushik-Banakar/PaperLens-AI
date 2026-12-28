"""General meanings of the terms in our word list. They were written once and are used for everyone.

"Dropout" means the same in every paper, so asking the AI again for each paper and user would only
waste the free quota. The meanings are made without any paper, so nothing from the papers of one
user can get into them. What a term does in one paper is asked separately.
"""

import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

from app.concepts.schemas import Depth, Prerequisite

FILE = Path(__file__).with_name("meanings.json")


class Meaning(BaseModel):
    definition: str
    example: str
    prerequisites: list[Prerequisite]
    model: str


def find_meaning(key: str, depth: Depth) -> Meaning | None:
    """For the key of a term, as "simplify" makes it."""
    saved = load().get(key, {}).get(depth)
    return Meaning.model_validate(saved) if saved else None


@lru_cache
def load() -> dict[str, dict[str, dict]]:
    """Term key -> depth -> meaning."""
    return json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
