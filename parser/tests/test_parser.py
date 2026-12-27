"""Runs inside the parser image, without internet:

docker run --rm --network none paperlens-app-parser pytest -p no:cacheprovider
"""

import base64
import json
import os
import socket
import threading
import time

import pytest

from parser import server
from parser.basic import read_basic
from parser.checks import check
from parser.common import Rejected, clean, heading_level
from parser.helper import Helper, HelperFailed
from parser.pictures import PictureCutter

BODY = "The model reads every word and learns how the words relate to each other."


def make_pdf(pages: list[list[tuple[int, int, int, str]]], extra: str = "") -> bytes:
    """Build a small PDF. Each page is a list of (x, y, font size, text)."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", ""]
    objects.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    kids = []
    for lines in pages:
        drawing = extra + "".join(
            f"BT /F1 {size} Tf {x} {y} Td ({text}) Tj ET\n" for x, y, size, text in lines
        )
        objects.append(f"<< /Length {len(drawing)} >>\nstream\n{drawing}\nendstream")
        objects.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {len(objects)} 0 R >>"
        )
        kids.append(f"{len(objects)} 0 R")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"

    result, positions = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        positions.append(len(result))
        result += f"{number} 0 obj\n{body}\nendobj\n".encode("latin-1")
    table = "".join(f"{position:010d} 00000 n \n" for position in positions)
    size = len(objects) + 1
    result += (
        f"xref\n0 {size}\n0000000000 65535 f \n{table}"
        f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{len(result)}\n%%EOF"
    ).encode()
    return result


def article_page() -> list:
    lines = [(72, 700, 20, "A Small Test Paper"), (72, 650, 14, "1 Introduction")]
    lines += [(72, 620 - 14 * i, 11, BODY) for i in range(6)]
    lines += [(72, 500, 14, "1.1 Background")]
    lines += [(72, 470 - 14 * i, 11, BODY) for i in range(6)]
    return lines


PDF = make_pdf([article_page()])


# --- Checks


def test_a_normal_pdf_is_accepted():
    assert check(PDF) == {"page_count": 1}


@pytest.mark.parametrize(
    ("pdf", "code"),
    [
        (b"just some text", "NOT_A_PDF"),
        (b"%PDF-1.4\nbroken", "DAMAGED"),
        (make_pdf([[]]), "NO_TEXT"),
        (make_pdf([article_page()] * 51), "TOO_MANY_PAGES"),
    ],
)
def test_unusable_files_are_rejected_with_a_reason(pdf, code):
    with pytest.raises(Rejected) as problem:
        check(pdf)
    assert problem.value.code == code


# --- Text and pictures


def test_text_is_cleaned():
    assert clean(" a\x00b\u00a0 c\ud800 \n") == "ab c"
    assert clean("e\u0301") == "\u00e9"


def test_heading_levels_follow_the_numbering():
    titles = ["3 Model", "3.2 Attention", "3.2.1 Scaled", "A.1 Proof", "Abstract"]
    assert [heading_level(title) for title in titles] == [1, 2, 3, 2, 1]


def test_basic_reader_finds_headings_and_paragraphs():
    blocks = read_basic(PDF)
    headings = [(b["text"], b["level"]) for b in blocks if b["kind"] == "heading"]
    assert headings == [("1 Introduction", 1), ("1.1 Background", 2)]
    assert any(b["text"].count(BODY) == 6 for b in blocks if b["kind"] == "paragraph")


def test_basic_reader_reads_one_column_after_the_other():
    left = [(50, 700 - 14 * i, 9, f"left {i} one two three four") for i in range(20)]
    right = [(330, 700 - 14 * i, 9, f"right {i} one two three four") for i in range(20)]
    text = " ".join(block["text"] for block in read_basic(make_pdf([left + right])))
    assert text.index("left 19") < text.index("right 0")


def test_pictures_are_cut_from_the_right_place():
    # A black square, 100 points from the left and from the top.
    pdf = make_pdf([[]], extra="0 0 0 rg 100 592 100 100 re f\n")
    cutter = PictureCutter(pdf)
    picture = cutter.cut(1, (100, 100, 200, 200))
    assert base64.b64decode(picture["png"]).startswith(b"\x89PNG")
    assert picture["width"] == pytest.approx(108 * 200 / 72, abs=2)
    dark = cutter._image.crop((280, 280, 550, 550)).getextrema()
    assert dark == ((0, 0), (0, 0), (0, 0))
    assert cutter.cut(1, (5, 5, 5, 5)) is None
    assert cutter.cut(1, (float("nan"), 0, 10, 10)) is None
    assert cutter.cut(1, (900, 900, 950, 950)) is None


def test_unusual_parts_do_not_stop_the_main_reader():
    """One paper with a table of contents fell back to the basic reader."""
    from docling_core.types.doc import BoundingBox, DoclingDocument, ProvenanceItem, Size, TableData
    from docling_core.types.doc.labels import DocItemLabel

    from parser.structured import StructuredReader

    document = DoclingDocument(name="paper")
    document.add_page(page_no=1, size=Size(width=612, height=792))
    box = BoundingBox(l=100, t=100, r=300, b=200)
    place = ProvenanceItem(page_no=1, bbox=box, charspan=(0, 0))
    contents = document.add_table(TableData(), label=DocItemLabel.DOCUMENT_INDEX, prov=place)
    block = StructuredReader._to_block(contents, document, PictureCutter(PDF))
    assert (block["kind"], block["text"]) == ("table", "")
    assert block["picture"]


# --- Stopping bad work


def make_sleeper():
    return lambda pdf: time.sleep(60)


def make_crasher():
    return lambda pdf: os._exit(1)


@pytest.mark.parametrize(
    ("make_function", "seconds", "cancelled", "reason"),
    [
        (make_sleeper, 1.5, False, "out of time"),
        (make_sleeper, 30, True, "cancelled"),
        (make_crasher, 30, False, "crashed"),
    ],
)
def test_bad_work_is_stopped(make_function, seconds, cancelled, reason):
    helper = Helper(make_function)
    started = time.monotonic()
    with pytest.raises(HelperFailed, match=reason):
        helper.ask(b"pdf", seconds, lambda: cancelled)
    assert not helper.is_running
    assert time.monotonic() - started < 15


def test_the_backup_reader_takes_over():
    result = server.Parser(make_reader=make_crasher).read(PDF, lambda: False)
    assert result["method"] == "basic"
    assert result["blocks"]


# --- The whole service, with the real models


def ask(path: str, action: str, pdf: bytes) -> dict:
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(600)
        client.connect(path)
        client.sendall(json.dumps({"action": action, "size": len(pdf)}).encode() + b"\n" + pdf)
        with client.makefile("rb") as stream:
            return json.loads(stream.read(int.from_bytes(stream.read(8), "big")))


def test_service_reads_a_pdf_with_the_models(tmp_path, monkeypatch):
    path = str(tmp_path / "parser.sock")
    monkeypatch.setattr(server, "SOCKET_PATH", path)
    threading.Thread(target=server.serve, daemon=True).start()
    while not os.path.exists(path):
        time.sleep(0.05)

    assert ask(path, "check", PDF)["page_count"] == 1
    assert ask(path, "check", b"%PDF-1.4\nbroken") == {"error": "DAMAGED"}
    result = ask(path, "read", PDF)
    assert result["method"] == "structured"
    assert "1 Introduction" in [block["text"] for block in result["blocks"]]
