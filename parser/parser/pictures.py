"""Cut figures, tables and equations out of the page as PNG pictures."""

import base64
import io
import math

import pypdfium2 as pdfium

SCALE = 200 / 72  # 200 dots per inch. A PDF point is 1/72 inch.
MAX_PAGE_PIXELS = 5000
MIN_POINTS = 8
MARGIN = 4


class PictureCutter:
    def __init__(self, pdf: bytes):
        self._document = pdfium.PdfDocument(pdf)
        self._page_number = 0
        self._image = None

    def cut(self, page_number: int, box: tuple[float, float, float, float]) -> dict | None:
        """The box is left, top, right, bottom in points from the top left corner."""
        if not all(math.isfinite(value) for value in box):
            return None
        left, top, right, bottom = box
        if right - left < MIN_POINTS or bottom - top < MIN_POINTS:
            return None

        page = self._document[page_number - 1]
        width, height = page.get_size()
        scale = min(SCALE, MAX_PAGE_PIXELS / max(width, height))
        if page_number != self._page_number:  # Keep the latest page: neighbours reuse it.
            self._image = page.render(scale=scale).to_pil().convert("RGB")
            self._page_number = page_number

        area = (
            int(max(left - MARGIN, 0) * scale),
            int(max(top - MARGIN, 0) * scale),
            int(min(right + MARGIN, width) * scale),
            int(min(bottom + MARGIN, height) * scale),
        )
        if area[2] <= area[0] or area[3] <= area[1]:
            return None  # Outside the page.
        picture = self._image.crop(area)
        output = io.BytesIO()
        picture.save(output, format="PNG", optimize=True)
        return {
            "png": base64.b64encode(output.getvalue()).decode("ascii"),
            "width": picture.width,
            "height": picture.height,
        }
