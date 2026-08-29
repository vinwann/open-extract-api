"""Renders PDF pages to PNG using pypdfium2.

The resulting PNG's pixel dimensions establish the canonical bounding-box
coordinate space used by every downstream provider, the annotator, and the
frontend.
"""

from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium


@dataclass(frozen=True)
class RenderedPage:
    """A rendered page image and its pixel dimensions."""

    image_path: Path
    width: int
    height: int


def render_page(pdf_path: Path, page_number: int, output_path: Path, scale: float) -> RenderedPage:
    """Render one page of a PDF to a PNG file.

    Args:
        pdf_path: Path to the source PDF.
        page_number: One-based page number to render.
        output_path: Destination path for the rendered PNG.
        scale: Render scale factor (1.0 == 72 DPI).

    Returns:
        The rendered page's path and pixel dimensions.
    """
    pdf = pdfium.PdfDocument(str(pdf_path))
    try:
        page = pdf[page_number - 1]
        bitmap = page.render(scale=scale)
        pil_image = bitmap.to_pil().convert("RGB")
    finally:
        pdf.close()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    pil_image.save(output_path, format="PNG")
    return RenderedPage(image_path=output_path, width=pil_image.width, height=pil_image.height)
