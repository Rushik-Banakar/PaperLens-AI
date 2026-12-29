"""Reads the web version of a paper on arXiv. The online version of the app uses this.

arXiv makes these pages from the authors' LaTeX files with a program called LaTeXML. They already
have the sections, tables and exact formulas, so no large models are needed, unlike for a PDF.
The class names that start with "ltx_" are explained in its manual: https://math.nist.gov/~BMiller/LaTeXML
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from html.parser import HTMLParser

MAX_DEPTH = 150  # Deeper elements are flattened. Normal papers stay below 50.
MAX_BLOCKS = 5_000
MAX_TEXT = 50_000  # Characters in one block.
MAX_ROWS = 300
# A shorter page is only a note that the conversion failed.
LEAST_TEXT = 3_000

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}
SKIPPED_TAGS = {"script", "style", "nav", "button", "svg"}
SKIPPED = {
    "ltx_authors",
    "ltx_dates",
    "ltx_ERROR",
    "ltx_keywords",
    "ltx_pagination",
    "ltx_role_footnotemark",
    "ltx_title_document",
    "ltx_TOC",
}
LEVELS = {
    "ltx_title_abstract": 1,
    "ltx_title_acknowledgements": 1,
    "ltx_title_appendix": 1,
    "ltx_title_bibliography": 1,
    "ltx_title_chapter": 1,
    "ltx_title_section": 1,
    "ltx_title_subsection": 2,
    "ltx_title_subsubsection": 3,
}
INVISIBLE = re.compile("[\u200b\u2060-\u2064\ufeff\x00]")
SPACED = set("=<>≤≥≠≈≡∼→←↦∈∉⊂⊆∀∃∣|∥+−±×⋅·≻≺∝")
NUMBER = re.compile(r"\((?:\d{1,3}[a-z]?|[A-Z]\.?\d{1,3})\)")
DRAWN = re.compile(r"\\(?:hbox|vbox|pgf|special)")
REFERENCE = re.compile(r"~?\\(?:eq|c|C)?ref\{[^{}]*\}")
AFTER_LATEX = re.compile(r"\s*\\quad\s*\([\w.]+\)$")


@dataclass
class Node:
    tag: str
    attributes: dict[str, str] = field(default_factory=dict)
    children: list["Node | str"] = field(default_factory=list)

    def __post_init__(self):
        self.classes = set(self.attributes.get("class", "").split())

    @property
    def nodes(self) -> list["Node"]:
        return [child for child in self.children if isinstance(child, Node)]

    def find(self, *names: str) -> Iterator["Node"]:
        """Every element below this one with one of these classes, but not those inside a match."""
        for child in self.nodes:
            if child.classes & set(names) or child.tag in names:
                yield child
            else:
                yield from child.find(*names)


@dataclass
class WebBlock:
    kind: str
    text: str = ""
    level: int | None = None
    caption: str = ""
    # Addresses as they are in the page. Several ones are parts of the same figure.
    images: list[str] = field(default_factory=list)


@dataclass
class WebPaper:
    title: str
    blocks: list[WebBlock]


def read(html: str) -> WebPaper | None:
    """Returns None if the page has no complete article."""
    builder = _TreeBuilder()
    builder.feed(html)
    article = next(builder.root.find("ltx_document"), None)
    if article is None:
        return None
    title = next(article.find("ltx_title_document"), None)
    reader = _Reader()
    reader.walk(article)
    blocks = reader.blocks[:MAX_BLOCKS]
    if sum(len(block.text) for block in blocks) < LEAST_TEXT:
        return None
    if not any(block.kind == "heading" for block in blocks):
        return None
    return WebPaper(_plain(title) if title else "", blocks)


def latex_of(text: str) -> str:
    """The formula of an equation block, without the number that we put behind it."""
    return AFTER_LATEX.sub("", text)


class _TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("")
        self._open = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, {name: value or "" for name, value in attrs})
        self._open[-1].children.append(node)
        if tag not in VOID and len(self._open) < MAX_DEPTH:
            self._open.append(node)

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, {name: value or "" for name, value in attrs})
        self._open[-1].children.append(node)

    def handle_endtag(self, tag):
        for index in range(len(self._open) - 1, 0, -1):
            if self._open[index].tag == tag:
                del self._open[index:]
                return

    def handle_data(self, data):
        self._open[-1].children.append(data)


class _Reader:
    def __init__(self):
        self.blocks: list[WebBlock] = []
        self._start = ""  # A small title like "Baselines." belongs to the next paragraph.

    def walk(self, node: Node) -> None:
        for child in node.nodes:
            self._read(child)

    def _read(self, node: Node) -> None:
        classes = node.classes
        if classes & SKIPPED or node.tag in SKIPPED_TAGS:
            return
        if "ltx_title" in classes:
            self._read_title(node)
        elif node.tag == "figure" or "ltx_float" in classes:
            self._read_figure(node)
        elif classes & {"ltx_equation", "ltx_equationgroup"}:
            self._read_equation(node)
        elif "ltx_tabular" in classes:
            self._add(WebBlock("table", _table(node)))
        elif classes & {"ltx_listing", "ltx_verbatim"}:
            self._add(WebBlock("code", _lines(node)))
        elif classes & {"ltx_item", "ltx_bibitem"}:
            self._read_item(node)
        elif "ltx_p" in classes or node.tag == "p":
            self._read_text(node, "paragraph")
        else:
            self.walk(node)

    def _read_title(self, node: Node) -> None:
        level = next((LEVELS[name] for name in node.classes if name in LEVELS), None)
        text = _plain(node)
        if level:
            self._start = ""
            self._add(WebBlock("heading", text, level))
        elif text:
            self._start = text if text.endswith((".", ":", "?", "!")) else f"{text}."

    def _read_text(self, node: Node, kind: str, start: str = "") -> None:
        notes: list[str] = []
        text = _plain(node, notes)
        # A formula or table can stand inside a paragraph.
        inner = list(node.find("ltx_equation", "ltx_equationgroup", "ltx_tabular"))
        if text:
            text = " ".join(part for part in (self._start, start, text) if part)
            self._start = ""
            self._add(WebBlock(kind, text))
        for other in inner:
            self._read(other)
        for note in notes:
            self._add(WebBlock("footnote", note))

    def _read_item(self, node: Node) -> None:
        tag = next((child for child in node.nodes if "ltx_tag" in child.classes), None)
        mark = _plain(tag) if tag else ""
        if not any(c.isalnum() for c in mark):
            mark = ""  # Only a bullet.
        if "ltx_bibitem" in node.classes:
            parts = [_plain(child) for child in node.nodes if child is not tag]
            self._add(WebBlock("list_item", " ".join([mark, *parts]).strip()))
            return
        is_first = True
        for child in node.nodes:
            if child is tag:
                continue
            paragraphs = [child] if child.tag == "p" else child.nodes
            for part in paragraphs:
                if "ltx_p" in part.classes:
                    self._read_text(part, "list_item", mark if is_first else "")
                    is_first = False
                else:
                    self._read(part)

    def _read_equation(self, node: Node) -> None:
        if any(DRAWN.search(math.attributes.get("alttext", "")) for math in node.find("math")):
            # The website cannot show a drawing inside a formula, but it can show its words.
            self._add(WebBlock("paragraph", _plain(node)))
            return
        rows = list(node.find("ltx_eqn_row")) or [node]
        lines: list[str] = []
        number = ""
        for row in rows:
            cells = [
                " ".join(filter(None, (_latex(math) for math in cell.find("math"))))
                for cell in list(row.find("ltx_eqn_cell")) or [row]
            ]
            line = " & ".join(cell for cell in cells if cell)
            tag = next(row.find("ltx_tag_equation", "ltx_tag_equationgroup"), None)
            found = _plain(tag) if tag else ""
            if line:
                lines.append(line)
            if NUMBER.fullmatch(found):
                if number:  # Every line has its own number.
                    self._add_equation(lines[:-1], number)
                    lines = lines[-1:]
                number = found
        self._add_equation(lines, number)

    def _add_equation(self, lines: list[str], number: str) -> None:
        if not lines:
            return
        latex = lines[0].replace(" & ", " ")
        if len(lines) > 1:
            latex = "\\begin{aligned} " + " \\\\ ".join(lines) + " \\end{aligned}"
        self._add(WebBlock("equation", f"{latex} \\quad {number}" if number else latex))

    def _read_figure(self, node: Node) -> None:
        captions = [child for child in node.nodes if "ltx_caption" in child.classes]
        if not captions:
            captions = list(node.find("ltx_caption"))[:1]
        caption = _plain(captions[0]) if captions else ""
        images = [
            image.attributes.get("src", "")
            for image in node.find("img")
            if "ltx_graphics" in image.classes
        ]
        tables = [_table(table) for table in node.find("ltx_tabular")]
        tables = [table for table in tables if table]
        if images and "ltx_table" not in node.classes:
            self._add(WebBlock("figure", caption=caption, images=images))
        elif tables:
            for index, table in enumerate(tables):
                self._add(WebBlock("table", table, caption=caption if index == 0 else ""))
        elif images:
            self._add(WebBlock("figure", caption=caption, images=images))
        else:
            listing = _lines(node)
            if listing:  # An algorithm or an example, written as text.
                self._add(WebBlock("code", listing))
                self._add(WebBlock("paragraph", caption))
            else:
                self._add(WebBlock("figure", caption=caption))

    def _add(self, block: WebBlock) -> None:
        block.text = block.text[:MAX_TEXT]
        block.caption = block.caption[:MAX_TEXT]
        if block.text or block.caption or block.images:
            self.blocks.append(block)


def _plain(node: Node, notes: list[str] | None = None) -> str:
    """All text in one line. Footnotes are put into "notes" instead."""
    return " ".join(INVISIBLE.sub("", "".join(_pieces(node, notes))).split())


def _pieces(node: Node, notes: list[str] | None) -> Iterator[str]:
    for child in node.children:
        if isinstance(child, str):
            yield child
            continue
        classes = child.classes
        if child.tag == "math":
            yield _math(child)
        elif "ltx_note" in classes:
            content = next(child.find("ltx_note_content"), None)
            if content and notes is not None and "ltx_role_footnote" in classes:
                notes.append(_footnote(content))
        elif child.tag == "br":
            yield " "
        elif child.tag == "svg":
            yield f" {_plain(child)} "
        elif child.tag in SKIPPED_TAGS or classes & (
            SKIPPED | {"ltx_equation", "ltx_equationgroup", "ltx_tabular"}
        ):
            continue
        else:
            yield from _pieces(child, notes)


def _footnote(content: Node) -> str:
    mark = next(content.find("ltx_note_mark"), None)
    rest = Node(
        "",
        children=[
            child
            for child in content.children
            if isinstance(child, str)
            or not child.classes & {"ltx_note_mark", "ltx_note_type", "ltx_tag_note"}
        ],
    )
    return f"{_plain(mark) if mark else ''} {_plain(rest)}".strip()


def _lines(node: Node) -> str:
    """The text of a listing. Its lines stay lines."""
    lines = [_plain(line) for line in node.find("ltx_listingline")]
    if not lines:
        lines = [_plain(part) for part in node.find("ltx_p")]
    return "\n".join(line for line in lines if line)


def _table(node: Node) -> str:
    """As Markdown. A cell over several columns or rows is followed by empty ones."""
    rows: list[list[str]] = []
    blocked: dict[int, int] = {}  # Column: how many more rows a cell from above needs.
    for row in list(node.find("ltx_tr"))[:MAX_ROWS]:
        cells: list[str] = []

        def skip_blocked(cells=cells) -> None:
            while blocked.get(len(cells), 0) > 0:
                blocked[len(cells)] -= 1
                cells.append("")

        for cell in row.find("ltx_td", "ltx_th"):
            skip_blocked()
            wide, high = _span(cell, "colspan"), _span(cell, "rowspan")
            text = _plain(cell) or " / ".join(
                part for inner in cell.find("ltx_td", "ltx_th") if (part := _plain(inner))
            )
            for column in range(wide):
                if high > 1:
                    blocked[len(cells)] = high - 1
                cells.append(text.replace("|", "\\|") if column == 0 else "")
        skip_blocked()
        if any(cells):
            rows.append(cells)
    if not rows:
        return ""
    width = max(map(len, rows))
    lines = [f"| {' | '.join(row + [''] * (width - len(row)))} |" for row in rows]
    lines.insert(1, "|" + "---|" * width)
    return "\n".join(lines)


def _span(cell: Node, name: str) -> int:
    value = cell.attributes.get(name, "1")
    return min(max(int(value), 1), 50) if value.isdecimal() else 1


def _latex(math: Node) -> str:
    latex = INVISIBLE.sub("", math.attributes.get("alttext", ""))
    latex = REFERENCE.sub("", latex.replace("\\displaystyle", ""))
    return " ".join(latex.split())


def _math(math: Node) -> str:
    """A formula inside a sentence as simple text, such as "d_model/√(d_k)"."""
    inner = next((child for child in math.nodes if child.tag == "semantics"), math)
    parts = [child for child in inner.nodes if not child.tag.startswith("annotation")]
    return " ".join("".join(map(_symbols, parts)).split())


def _symbols(node: Node) -> str:
    if node.tag == "svg" or (node.tag == "mtext" and node.nodes):
        return _plain(node)  # Words in a drawing.
    if node.tag in ("mi", "mn", "mo", "mtext", "ms"):
        text = INVISIBLE.sub("", "".join(c for c in node.children if isinstance(c, str)))
        return f" {text} " if node.tag == "mo" and text in SPACED else text
    parts = [
        _symbols(child).strip() if node.tag != "mrow" else _symbols(child) for child in node.nodes
    ]
    if node.tag in ("msub", "munder") and len(parts) == 2:
        return f"{parts[0]}_{_grouped(parts[1])}"
    if node.tag == "msup" and len(parts) == 2:
        return parts[0] + (parts[1] if parts[1] in "′″" else f"^{_grouped(parts[1])}")
    if node.tag in ("msubsup", "munderover") and len(parts) == 3:
        return f"{parts[0]}_{_grouped(parts[1])}^{_grouped(parts[2])}"
    if node.tag == "mover" and parts:
        return parts[0]  # A hat or a line above a letter.
    if node.tag == "mfrac" and len(parts) == 2:
        return "/".join(map(_grouped, parts))
    if node.tag == "msqrt":
        return f"√{_grouped(''.join(parts))}"
    if node.tag == "mtr":
        return ", ".join(parts)
    if node.tag == "mtable":
        return "; ".join(parts)
    return "".join(parts)


def _grouped(text: str) -> str:
    return text if re.fullmatch(r"[\w.∗*†⊤+−-]*", text) else f"({text})"
