"""Papers that the online version reads from arXiv's web pages."""

import io

import httpx2
import pytest
from helpers import allow_ai
from PIL import Image

from app.core.config import get_demo_settings
from app.demo import service as demo
from app.papers import arxiv, web_import, web_version
from app.search import indexer

SECRET = "a-secret-that-is-long-enough-for-this"
WORDS = "Cats sleep 12 hours. " * 200


def math(latex, inside):
    note = f'<annotation encoding="application/x-tex">{latex}</annotation>'
    return f'<math alttext="{latex}"><semantics><mrow>{inside}</mrow>{note}</semantics></math>'


ROOT_D = math(r"\sqrt{d_k}", "<msqrt><msub><mi>d</mi><mi>k</mi></msub></msqrt>")
EQUATION = math(r"\displaystyle s=\frac{q}{2}", "<mi>s</mi>")
PAGE = f"""<!DOCTYPE html><html><head><title>x</title><script>evil()</script></head><body>
<nav class="ltx_TOC">Contents</nav>
<article class="ltx_document">
<h1 class="ltx_title ltx_title_document">All About<br>Cats</h1>
<div class="ltx_authors">Ada Lovelace</div>
<div class="ltx_abstract"><h6 class="ltx_title ltx_title_abstract">Abstract</h6>
<p class="ltx_p">We study cats.</p></div>
<section class="ltx_section"><h2 class="ltx_title ltx_title_section">
<span class="ltx_tag">1 </span>Sleep</h2>
<div class="ltx_para"><p class="ltx_p">{WORDS}</p></div>
<div class="ltx_para"><p class="ltx_p">Divide by {ROOT_D}
like others<span class="ltx_note ltx_role_footnote"><sup class="ltx_note_mark">1</sup>
<span class="ltx_note_outer"><span class="ltx_note_content"><sup class="ltx_note_mark">1</sup>
<span class="ltx_tag ltx_tag_note">1</span>A small note.</span></span></span>.<script>x</script></p>
<table class="ltx_equation"><tbody><tr class="ltx_eqn_row">
<td class="ltx_eqn_cell">{EQUATION}</td>
<td class="ltx_eqn_cell"><span class="ltx_tag ltx_tag_equation">(1)</span></td></tr></tbody></table>
</div>
<ul><li class="ltx_item"><span class="ltx_tag ltx_tag_item">•</span>
<div class="ltx_para"><p class="ltx_p">First point</p></div></li></ul>
<figure class="ltx_figure"><img class="ltx_graphics" src="2401.00001v1/x1.png">
<img class="ltx_graphics" src="2401.00001v1/x2.png">
<figcaption class="ltx_caption">Figure 1: Two cats.</figcaption></figure>
<figure class="ltx_table"><figcaption class="ltx_caption">Table 1: Hours.</figcaption>
<table class="ltx_tabular"><tbody>
<tr class="ltx_tr"><th class="ltx_td" rowspan="2">Cat</th>
<td class="ltx_td" colspan="2">Hours</td></tr>
<tr class="ltx_tr"><td class="ltx_td">Day</td><td class="ltx_td">a|b</td></tr>
</tbody></table></figure>
</section>
<section class="ltx_bibliography"><h2 class="ltx_title ltx_title_bibliography">References</h2>
<ul><li class="ltx_bibitem"><span class="ltx_tag">[1]</span>
<span class="ltx_bibblock">A. Cat.</span>
</li></ul></section>
</article></body></html>"""


def png(width=100, height=50, color="black"):
    output = io.BytesIO()
    Image.new("RGB", (width, height), color).save(output, "PNG")
    return output.getvalue()


# --- Reading


def test_the_page_becomes_an_article():
    paper = web_version.read(PAGE)
    assert paper.title == "All About Cats"
    found = [(block.kind, block.text) for block in paper.blocks]
    assert found == [
        ("heading", "Abstract"),
        ("paragraph", "We study cats."),
        ("heading", "1 Sleep"),
        ("paragraph", WORDS.strip()),
        ("paragraph", "Divide by √d_k like others."),
        ("footnote", "1 A small note."),
        ("equation", r"s=\frac{q}{2} \quad (1)"),
        ("list_item", "First point"),
        ("figure", ""),
        ("table", "| Cat | Hours |  |\n|---|---|---|\n|  | Day | a\\|b |"),
        ("heading", "References"),
        ("list_item", "[1] A. Cat."),
    ]
    figure, table = paper.blocks[8], paper.blocks[9]
    assert (figure.caption, len(figure.images)) == ("Figure 1: Two cats.", 2)
    assert table.caption == "Table 1: Hours."


def test_a_page_without_the_article_is_not_used():
    assert web_version.read("<p>Conversion failed</p>") is None
    assert web_version.read('<article class="ltx_document"><p class="ltx_p">Oh</p>') is None


def test_equations_with_several_lines():
    cell = '<td class="ltx_eqn_cell">{}</td>'
    row = f'<tr class="ltx_eqn_row">{cell}{cell}</tr>'
    rows = row.format(math("a", ""), math("=b", "")) + row.format("", math("=c", ""))
    page = PAGE.replace("</article>", f'<table class="ltx_equationgroup">{rows}</table></article>')
    text = web_version.read(page).blocks[-1].text
    assert text == r"\begin{aligned} a & =b \\ =c \end{aligned}"
    assert web_version.latex_of(r"s=1 \quad (12)") == "s=1"
    assert web_version.latex_of(r"f(1)") == "f(1)"


def test_formulas_that_the_website_could_not_show():
    linked = math(r"a=b\text{, using~\ref{thm:main}}", "<mi>a</mi>")
    block = web_version.read(PAGE.replace(EQUATION, linked)).blocks[6]
    assert web_version.latex_of(block.text) == r"a=b\text{, using}"

    word = "<svg><foreignObject><span>Retrieve</span></foreignObject></svg>"
    drawn = math(r"\hbox to46pt{\pgfpicture}", f"<mi>p</mi><mo>=</mo><mtext>{word}</mtext>")
    block = web_version.read(PAGE.replace(EQUATION, drawn)).blocks[6]
    assert (block.kind, block.text) == ("paragraph", "p = Retrieve (1)")


def test_deep_and_broken_pages_do_not_crash():
    deep = '<article class="ltx_document">' + "<div>" * 50_000 + PAGE
    web_version.read(deep)
    web_version.read(PAGE[: len(PAGE) // 2])


# --- Pictures


def test_parts_of_a_figure_become_one_picture():
    one = web_import.make_picture([png(300, 200)])
    both = web_import.make_picture([png(300, 200), png(300, 200)])
    assert both.width > one.width * 2 and both.height == one.height
    assert Image.open(io.BytesIO(both.png)).format == "PNG"


def test_large_and_broken_pictures(monkeypatch):
    large = web_import.make_picture([png(5000, 1000)])
    assert (large.width, large.height) == (1200, 240)
    assert web_import.make_picture([b"<svg onload='evil()'></svg>", b""]) is None
    monkeypatch.setattr(web_import, "MAX_PIXELS", 100)
    assert web_import.make_picture([png()]) is None


# --- Adding


@pytest.fixture
def internet(monkeypatch):
    """The answers by address, and the opened addresses."""
    answers = {
        "https://arxiv.org/html/2401.00001": (200, PAGE.encode()),
        "https://arxiv.org/html/2401.00001v1/x1.png": (200, png()),
        "https://arxiv.org/html/2401.00001v1/x2.png": (200, png()),
    }
    opened = []

    def answer(request):
        opened.append(str(request.url))
        status, content = answers.get(str(request.url), (404, b""))
        return httpx2.Response(status, content=content)

    transport = httpx2.MockTransport(answer)
    monkeypatch.setattr(
        arxiv, "new_client", lambda timeout=1: httpx2.Client(transport=transport, timeout=timeout)
    )
    return answers, opened


@pytest.fixture
def online(ada, monkeypatch):
    """Ada uses the online version."""
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("PROXY_SECRET", SECRET)
    get_demo_settings.cache_clear()
    ada.headers |= {"X-Proxy-Secret": SECRET, "X-Visitor-Address": "1.2.3.4"}
    return ada


def add(browser, arxiv_id="2401.00001"):
    return browser.post("/api/v1/papers/import", json={"arxiv": arxiv_id})


def test_a_found_paper_is_in_the_library_at_once(online, internet, ai):
    answer = add(online)
    assert answer.status_code == 202, answer.text
    paper = answer.json()["paper"]
    assert (paper["title"], paper["status"], paper["page_count"]) == (
        "All About Cats",
        "ready",
        None,
    )
    assert online.get("/api/v1/papers").json()["items"][0]["id"] == paper["id"]

    address = f"/api/v1/papers/{paper['id']}"
    blocks = online.get(f"{address}/article").json()["blocks"]
    assert {block["page"] for block in blocks} == {0}
    assert blocks[8]["picture"]
    assert online.get(f"{address}/pictures/8").content.startswith(b"\x89PNG")
    figures = online.get(f"{address}/figures").json()
    assert "Figure 1" in str(figures) and "Table 1" in str(figures)

    # We never had its PDF.
    pdf = online.get(f"{address}/pdf", follow_redirects=False)
    assert (pdf.status_code, pdf.headers["location"]) == (307, "https://arxiv.org/pdf/2401.00001")

    # Questions work without a worker.
    allow_ai(online)
    ai.default = "They sleep half of the day [C1]."
    asked = online.post(
        f"{address}/questions",
        json={
            "id": "7a1c2b1e-9999-4222-8333-444455556666",
            "question": "How many hours do cats sleep?",
        },
    )
    assert "They sleep half of the day [C1]." in asked.text

    _, opened = internet
    opened.clear()
    again = add(online).json()
    assert (again["already_existed"], again["paper"]["id"], opened) == (True, paper["id"], [])


def test_the_website_prepares_the_search(online, internet, owner_connection, monkeypatch):
    paper_id = add(online).json()["paper"]["id"]
    address = f"/api/v1/papers/{paper_id}/search-index"

    def version():
        return owner_connection.execute("SELECT max(indexed_version) FROM papers").fetchone()[0]

    # Another request is already doing it.
    with owner_connection.transaction():
        lock = "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))"
        owner_connection.execute(lock, [f"index:{paper_id}"])
        assert online.post(address).status_code == 204
        assert version() is None
        allow_ai(online)
        asked = online.post(
            f"/api/v1/papers/{paper_id}/questions",
            json={"id": "7a1c2b1e-9999-4222-8333-444455556666", "question": "How long?"},
        )
        assert asked.json()["code"] == "NOT_INDEXED"

    assert online.post(address).status_code == 204
    assert version() == indexer.VERSION
    monkeypatch.setattr(indexer, "_index", lambda *_: pytest.fail("It was already done"))
    assert online.post(address).status_code == 204


def test_an_equation_keeps_the_formula_of_the_authors(online, internet, ai):
    paper_id = add(online).json()["paper"]["id"]
    allow_ai(online)
    ai.default = {
        "latex": "wrong",
        "unreadable": "everything",
        "summary": "Half of q.",
        "simple": "Half.",
        "intuition": "It halves.",
        "symbols": [],
        "steps": [],
        "prerequisites": [],
    }
    address = f"/api/v1/papers/{paper_id}/equations/6"
    answer = online.post(address, json={"part": "explanation"})
    assert answer.status_code == 200, answer.text
    content = answer.json()["content"]
    assert (content["latex"], content["unreadable"]) == (r"s=\frac{q}{2}", "")
    assert "exact equation" in ai.requests[-1]["messages"][0]["content"]


def test_papers_that_cannot_be_added(online, internet):
    answers, _ = internet
    missing = add(online, "1412.6980")
    assert (missing.status_code, missing.json()["code"]) == (422, "NO_WEB_VERSION")
    answers["https://arxiv.org/html/2401.00001"] = (500, b"")
    assert add(online).json()["code"] == "ARXIV_UNAVAILABLE"
    long = PAGE.replace("We study cats.", "word " * 100 + "</p>" + f"<p>{'x' * 40_000}</p>" * 8)
    answers["https://arxiv.org/html/2401.00001"] = (200, long.encode())
    assert add(online).json()["code"] == "TOO_LONG"
    assert online.get("/api/v1/papers").json()["total"] == 0


def test_pictures_only_come_from_arxiv(online, internet):
    answers, opened = internet
    bad = [
        "https://evil.example/x.png",
        "//evil.example/x.png",
        "/login",
        "../../abs/1",
        "http://[x",
    ]
    page = PAGE.replace("2401.00001v1/x1.png", bad[0])
    for address in bad:
        page = page.replace(
            "</article>",
            f'<figure><img class="ltx_graphics" src="{address}"></figure></article>',
            1,
        )
    answers["https://arxiv.org/html/2401.00001"] = (200, page.encode())
    assert add(online).status_code == 202
    assert [url for url in opened if not url.startswith("https://arxiv.org/html/")] == [
        "https://export.arxiv.org/api/query?id_list=2401.00001"
    ]


def test_everybody_can_add_a_few_papers(online, internet, monkeypatch):
    answers, _ = internet
    monkeypatch.setattr(web_import, "ADDED_BY_ACCOUNT", 1)
    answers["https://arxiv.org/html/2401.00002"] = (200, PAGE.encode() + b" ")
    first = add(online).json()["paper"]["id"]
    assert add(online, "2401.00002").json()["code"] == "LIBRARY_FULL"
    online.delete(f"/api/v1/papers/{first}")
    assert add(online, "2401.00002").status_code == 202


def test_one_connection_cannot_add_endless_papers(online, internet, monkeypatch):
    monkeypatch.setattr(web_import, "ADDED_PER_CONNECTION", 1)
    paper_id = add(online).json()["paper"]["id"]
    online.delete(f"/api/v1/papers/{paper_id}")
    assert add(online).json()["code"] == "TOO_MANY_ATTEMPTS"


def test_there_must_be_room_in_the_database(online, internet, monkeypatch):
    monkeypatch.setattr(demo, "DATABASE_SIZE", 100 * demo.MB)
    refused = add(online)
    assert (refused.status_code, refused.json()["code"]) == (503, "NO_ROOM")
