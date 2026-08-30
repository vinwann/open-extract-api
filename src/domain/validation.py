"""Deterministic, non-AI validation of a page's canonical blocks.

Runs after merging, before the page is streamed back. Produces warnings only
— validation failures are surfaced to the caller, not silently corrected or
used to fabricate content.
"""

from src.domain.models import DocumentBlock


def _validate_bbox(block: DocumentBlock) -> list[str]:
    if block.bbox is None:
        return []
    warnings: list[str] = []
    bbox = block.bbox
    if bbox.x1 < bbox.x0 or bbox.y1 < bbox.y0:
        warnings.append(f"block {block.id}: bbox has inverted edges")
    normalized = (bbox.nx0, bbox.ny0, bbox.nx1, bbox.ny1)
    if any(value < 0.0 or value > 1.0 for value in normalized):
        warnings.append(f"block {block.id}: normalized bbox out of [0, 1] range")
    return warnings


def _validate_table(block: DocumentBlock) -> list[str]:
    if block.type != "table" or block.table is None:
        return []
    warnings: list[str] = []
    for row_index, row in enumerate(block.table.cells):
        for cell in row:
            if cell.rowspan < 1 or cell.colspan < 1:
                warnings.append(f"block {block.id}: row {row_index} has rowspan/colspan < 1")
    return warnings


def validate_blocks(blocks: list[DocumentBlock]) -> list[str]:
    """Check structural invariants across a page's blocks.

    Args:
        blocks: The page's canonical blocks after merging.

    Returns:
        Human-readable warnings for any invariant violations found. An empty
        list means every check passed.
    """
    warnings: list[str] = []
    seen_reading_orders: set[int] = set()

    for block in blocks:
        if block.reading_order in seen_reading_orders:
            warnings.append(f"block {block.id}: duplicate reading_order {block.reading_order}")
        seen_reading_orders.add(block.reading_order)

        if block.page_number < 1:
            warnings.append(f"block {block.id}: invalid page_number {block.page_number}")

        if not block.provenance.provider:
            warnings.append(f"block {block.id}: missing provenance provider")

        warnings.extend(_validate_bbox(block))
        warnings.extend(_validate_table(block))

    return warnings
