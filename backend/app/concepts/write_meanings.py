"""Fills meanings.json for new terms in the word list. Run it by hand after adding some:

    python -m app.concepts.write_meanings

It needs GROQ_API_KEY and only asks for what is missing, so it can be stopped at any time. It uses
a backup model, because the online demo needs the free quota of the main one.
"""

import json
import time

import httpx2
from pydantic import BaseModel, ValidationError

from app.ai import gateway
from app.concepts import meanings, prompt
from app.concepts.schemas import Prerequisite
from app.concepts.terms import glossary_terms, simplify

MODEL = next(model for model in gateway.MODELS if model.name == "openai/gpt-oss-120b")
AT_ONCE = 12
PAUSE = 22  # Seconds. The free plan allows 8,000 tokens a minute.
INSTRUCTIONS = """\
You write a dictionary of terms from machine learning papers. Your reader is {reader}.

The user message is JSON with numbered terms. All of them are from machine learning. Answer with
one JSON object with the key "terms": one object for every term, with exactly these keys:
- "number": the number of the term.
- "definition": what the term means in general, in 1 to 3 short sentences. It is shown
  alone, so never refer to another term of the list.
- "example": one short concrete example or analogy.
- "prerequisites": 1 to 3 concepts to understand first, as {{"term": "...", "reason": "..."}}. Use
  common technical names of 1 to 4 words, and one short sentence as the reason. Not the term itself.
Write plain English sentences without Markdown or LaTeX.
"""


class Entry(BaseModel):
    number: int
    definition: str
    example: str
    prerequisites: list[Prerequisite]


class Entries(BaseModel):
    terms: list[Entry]


def main() -> None:
    saved = json.loads(json.dumps(meanings.load()))
    terms = glossary_terms()
    for depth, reader in prompt.READERS.items():
        for _ in range(3):  # The model sometimes forgets a term.
            missing = [term for term in terms if depth not in saved.get(simplify(term), {})]
            for start in range(0, len(missing), AT_ONCE):
                group = missing[start : start + AT_ONCE]
                for term, entry in _ask(group, reader):
                    key = simplify(term)
                    saved.setdefault(key, {})[depth] = {
                        "definition": entry.definition.strip(),
                        "example": entry.example.strip(),
                        "prerequisites": [
                            item.model_dump()
                            for item in entry.prerequisites[:3]
                            if simplify(item.term) != key
                        ],
                        "model": MODEL.name,
                    }
                text = json.dumps(saved, ensure_ascii=False, indent=1, sort_keys=True)
                meanings.FILE.write_text(text + "\n", encoding="utf-8", newline="\n")
                done = sum(depth in entries for entries in saved.values())
                print(f"{depth}: {done} of {len(terms)}", flush=True)
                time.sleep(PAUSE)


def _ask(group: list[str], reader: str) -> list[tuple[str, Entry]]:
    numbered = [{"number": n, "term": term} for n, term in enumerate(group, start=1)]
    request = {
        "model": MODEL.name,
        "messages": [
            {"role": "system", "content": INSTRUCTIONS.format(reader=reader)},
            {"role": "user", "content": json.dumps({"terms": numbered})},
        ],
        "max_completion_tokens": 4000,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        **MODEL.options,
    }
    with httpx2.Client(timeout=90) as client:
        response = client.post(gateway.URL, json=request, headers=gateway._headers())
    if response.status_code == 429:
        wait = float(response.headers.get("retry-after", 60))
        print(f"The free quota is used up for {wait:.0f} seconds", flush=True)
        if wait > 300:
            raise SystemExit("Run this again later. Everything so far is saved.")
        time.sleep(wait)
        return []
    if response.status_code != 200:
        print(f"Status {response.status_code}", flush=True)
        return []
    try:
        answer = Entries.model_validate_json(response.json()["choices"][0]["message"]["content"])
    except ValidationError:
        print("The answer was not usable", flush=True)
        return []
    return [(group[e.number - 1], e) for e in answer.terms if 1 <= e.number <= len(group)]


if __name__ == "__main__":
    main()
