"""The main reader. Docling finds headings, columns, tables and figures with local models."""

import io

from docling.datamodel.base_models import ConversionStatus, DocumentStream, InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption

from parser.common import clean, heading_level
from parser.pictures import PictureCutter

KINDS = {
    "title": "title",
    "section_header": "heading",
    "list_item": "list_item",
    "formula": "equation",
    "table": "table",
    "document_index": "table",  # A table of contents.
    "picture": "figure",
    "chart": "figure",
    "code": "code",
    "footnote": "footnote",
}
BULLETS = ("•", "·", "∙", "–", "-")
WITH_PICTURE = ("equation", "table", "figure")


class StructuredReader:
    def __init__(self):
        options = PdfPipelineOptions(do_ocr=False)
        self._converter = DocumentConverter(
            allowed_formats=[InputFormat.PDF],
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)},
        )
        self._converter.initialize_pipeline(InputFormat.PDF)

    def read(self, pdf: bytes) -> list[dict]:
        source = DocumentStream(name="paper.pdf", stream=io.BytesIO(pdf))
        result = self._converter.convert(source)
        if result.status != ConversionStatus.SUCCESS:
            raise RuntimeError(f"Docling finished with status {result.status.value}")
        document = result.document

        # A caption belongs to its table or figure, so do not list it a second time.
        owners = [*document.tables, *document.pictures]
        captions = {caption.cref for owner in owners for caption in owner.captions}
        cutter = PictureCutter(pdf)
        blocks = []
        for item, _ in document.iterate_items():
            if item.self_ref in captions or not getattr(item, "prov", None):
                continue
            block = self._to_block(item, document, cutter)
            if block["text"] or block["picture"]:
                blocks.append(block)
        return blocks

    @staticmethod
    def _to_block(item, document, cutter: PictureCutter) -> dict:
        kind = KINDS.get(item.label.value, "paragraph")
        place = item.prov[0]
        block = {"kind": kind, "level": None, "page": place.page_no, "caption": "", "picture": None}
        if kind == "table":
            # The caption is saved separately, so keep only the rows.
            lines = clean(item.export_to_markdown(document)).splitlines()
            block["text"] = "\n".join(line for line in lines if line.startswith("|"))
        elif kind == "figure":
            block["text"] = ""
        else:
            # Docling leaves equations empty and keeps their raw text in "orig". A few kinds, such
            # as forms, have no text at all.
            text = getattr(item, "text", "") or getattr(item, "orig", "")
            block["text"] = clean(text)
        marker = clean(getattr(item, "marker", ""))
        if any(c.isalnum() for c in marker):
            # Docling removes the number of a list item, but papers refer to it: "see [13]".
            block["text"] = f"{marker} {block['text']}"
        if kind == "heading" and block["text"].startswith(BULLETS):
            block["kind"] = kind = "list_item"
        if kind in ("table", "figure"):
            block["caption"] = clean(item.caption_text(document))
        if kind == "heading":
            block["level"] = heading_level(block["text"])
        if kind in WITH_PICTURE:
            height = document.pages[place.page_no].size.height
            box = place.bbox.to_top_left_origin(page_height=height)
            block["picture"] = cutter.cut(place.page_no, (box.l, box.t, box.r, box.b))
        return block
