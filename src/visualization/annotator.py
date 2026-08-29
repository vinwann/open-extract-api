"""Draws canonical bounding boxes onto a rendered page image.

The annotator consumes the exact same canonical coordinates returned in the
page JSON, so ``JSON bbox == rectangle displayed on image`` always holds.
"""

from pathlib import Path

from PIL import Image, ImageDraw

from src.domain.models import DocumentBlock

_BOX_COLORS: dict[str, str] = {
    "heading": "#e0399e",
    "paragraph": "#3b82f6",
    "list": "#8b5cf6",
    "table": "#16a34a",
    "figure": "#f59e0b",
    "key_value": "#0891b2",
}
_DEFAULT_COLOR = "#6b7280"
_BOX_WIDTH = 2


def annotate_page(page_image_path: Path, blocks: list[DocumentBlock], output_path: Path) -> Path:
    """Draw one rectangle (and type label) per block onto a copy of the page image.

    Args:
        page_image_path: Path to the rendered, un-annotated page PNG.
        blocks: Canonical blocks with bounding boxes for this page.
        output_path: Where to write the annotated PNG.

    Returns:
        The path the annotated image was written to.
    """
    image = Image.open(page_image_path).convert("RGB")
    draw = ImageDraw.Draw(image)

    for block in blocks:
        if block.bbox is None:
            continue
        color = _BOX_COLORS.get(block.type, _DEFAULT_COLOR)
        box = (block.bbox.x0, block.bbox.y0, block.bbox.x1, block.bbox.y1)
        draw.rectangle(box, outline=color, width=_BOX_WIDTH)
        label = block.type
        text_y = max(0, block.bbox.y0 - 14)
        draw.rectangle((block.bbox.x0, text_y, block.bbox.x0 + 7 * len(label) + 4, text_y + 13), fill=color)
        draw.text((block.bbox.x0 + 2, text_y), label, fill="white")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path, format="PNG")
    return output_path
