"""Maps RapidOCR detection output into canonical blocks.

RapidOCR returns one axis-unaligned quadrilateral, recognized text, and a
confidence score per detected text line. Each line becomes its own paragraph
block (no paragraph grouping) sorted top-to-bottom, then left-to-right — a
deliberate MVP simplification, since RapidOCR does not report structure
(headings, tables, lists) the way Docling does.
"""

from typing import Any

from src.domain.models import BlockProvenance, BoundingBox, DocumentBlock, ProviderPageResult

PROVIDER_NAME = "unlimited_ocr"


def map_ocr_result(
    boxes: Any,  # noqa: ANN401
    texts: tuple[str, ...] | None,
    scores: tuple[float, ...] | None,
    page_number: int,
    page_width: int,
    page_height: int,
) -> ProviderPageResult:
    """Map RapidOCR's raw output for one page into a canonical `ProviderPageResult`.

    Args:
        boxes: RapidOCR's ``boxes`` array — one 4x2 quadrilateral per detected
            text line, in the same pixel space as the rendered page image, or
            None if nothing was detected.
        texts: Recognized text per detected line, parallel to ``boxes``.
        scores: Recognition confidence per detected line, parallel to ``boxes``.
        page_number: One-based page number these blocks belong to.
        page_width: Rendered page width in pixels.
        page_height: Rendered page height in pixels.

    Returns:
        A normalized provider result with one paragraph block per text line.
    """
    if boxes is None or texts is None:
        return ProviderPageResult(provider=PROVIDER_NAME, blocks=[], text="")

    entries = [(quad, text, score) for quad, text, score in zip(boxes, texts, scores or [None] * len(texts), strict=False) if text and text.strip()]
    entries.sort(key=lambda entry: (min(point[1] for point in entry[0]), min(point[0] for point in entry[0])))

    blocks: list[DocumentBlock] = []
    text_lines: list[str] = []
    for reading_order, (quad, text, score) in enumerate(entries):
        xs = [point[0] for point in quad]
        ys = [point[1] for point in quad]
        bbox = BoundingBox.from_pixels(min(xs), min(ys), max(xs), max(ys), page_width, page_height)
        blocks.append(
            DocumentBlock(
                id=f"ocr_b{reading_order}",
                type="paragraph",
                page_number=page_number,
                reading_order=reading_order,
                bbox=bbox,
                text=text,
                confidence=float(score) if score is not None else None,
                provenance=BlockProvenance(provider=PROVIDER_NAME, confidence=float(score) if score is not None else None),
            )
        )
        text_lines.append(text)

    return ProviderPageResult(provider=PROVIDER_NAME, blocks=blocks, text="\n".join(text_lines))
