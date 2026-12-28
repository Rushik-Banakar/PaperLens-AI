"""Things that several test files use."""

import base64
import json
import re
import zlib

import httpx2

from app.papers.parser_client import CheckResult, ReadResult, Stopped

PDF = b"%PDF-1.4 pretend paper"
PNG = b"\x89PNG\r\n\x1a\n pretend picture"
PASSWORD = "correct horse battery"


def block(kind="paragraph", text="Some text.", **changes) -> dict:
    values = {"kind": kind, "level": None, "text": text, "caption": "", "page": 1, "picture": None}
    return values | changes


PICTURE = {"png": base64.b64encode(PNG).decode(), "width": 20, "height": 10}
ARTICLE = {
    "method": "structured",
    "blocks": [
        block("heading", "A Very Good Paper", level=1),
        block("heading", "1 Introduction", level=1),
        block(),
        block("figure", "", caption="Figure 1: A cat.", picture=PICTURE),
    ],
}


class FakeParser:
    """Answers like the real parser. "during_read" runs while the paper is being read."""

    def __init__(self, article=ARTICLE, problem=None, during_read=lambda: None):
        self.article, self.problem, self.during_read = article, problem, during_read

    def check(self, pdf, keep_going):
        assert pdf.startswith(b"%PDF-")
        if self.problem:
            raise self.problem
        return CheckResult(page_count=7)

    def read(self, pdf, keep_going):
        self.during_read()
        if not keep_going():
            raise Stopped
        return ReadResult.model_validate(self.article)


def upload(browser, pdf=PDF, name="my_paper.pdf"):
    return browser.post(
        "/api/v1/papers",
        content=pdf,
        headers={"Content-Type": "application/pdf", "X-File-Name": name},
    )


def add_paper(browser, pdf=PDF) -> str:
    response = upload(browser, pdf)
    assert response.status_code == 202, response.text
    return response.json()["paper"]["id"]


def get_paper(browser, paper_id) -> dict:
    return browser.get(f"/api/v1/papers/{paper_id}").json()


def change_profile(browser, **changes):
    revision = browser.get("/api/v1/me").json()["revision"]
    response = browser.patch("/api/v1/me", json={"expected_revision": revision, **changes})
    assert response.status_code == 200, response.text


def allow_ai(browser, allowed=True):
    change_profile(browser, external_ai_consent=allowed)


def use_memory(browser, enabled=True):
    change_profile(browser, memory_enabled=enabled)


class FakeAi:
    """Answers like Groq. "replies" says what each next call returns, "default" the others."""

    def __init__(self):
        self.requests, self.replies, self.default = [], [], {}

    def handle(self, request):
        body = json.loads(request.content)
        # Each provider must only get its own key and its own models.
        is_cloudflare = request.url.host == "api.cloudflare.com"
        key = "cloudflare-key" if is_cloudflare else "test-key"
        assert request.headers["authorization"] == f"Bearer {key}"
        assert body["model"].startswith("@cf/") == is_cloudflare
        self.requests.append(body)
        reply = self.replies.pop(0) if self.replies else self.default
        if isinstance(reply, Exception):
            raise reply
        if isinstance(reply, httpx2.Response):
            return reply
        text = reply if isinstance(reply, str) else json.dumps(reply)
        usage = {"prompt_tokens": 100, "completion_tokens": 50}
        if body.get("stream"):
            # In small pieces, so that markers like "---" arrive in parts.
            pieces = [text[i : i + 3] for i in range(0, len(text), 3)]
            events = [{"choices": [{"delta": {"content": piece}}]} for piece in pieces]
            events.append({"choices": [], "usage": usage})
            lines = [f"data: {json.dumps(event)}\n\n" for event in events]
            return httpx2.Response(200, text="".join([*lines, "data: [DONE]\n\n"]))
        message = {"choices": [{"message": {"content": text}}], "usage": usage}
        return httpx2.Response(200, json=message)

    @property
    def models(self):
        return [request["model"] for request in self.requests]

    def sent(self, index=-1) -> dict:
        """The user message of a request."""
        return json.loads(self.requests[index]["messages"][1]["content"])


def _words(text):
    return {word.rstrip("s") for word in re.findall(r"\w+", text.lower()) if len(word) > 2}


class FakeSearchModels:
    """Compares words instead of meaning, but has the same functions as the real models."""

    def count_tokens(self, text):
        return len(text.split())

    def embed_question(self, text):
        vector = [0.01] * 384
        for word in _words(text):
            vector[zlib.crc32(word.encode()) % 384] += 1
        return vector

    def embed_passages(self, texts):
        return [self.embed_question(text) for text in texts]

    def rate(self, question, passages, max_seconds):
        return [4.0 * len(_words(question) & _words(text)) - 6 for text in passages]
