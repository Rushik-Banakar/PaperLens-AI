"""Things that several test files use."""

import base64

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
