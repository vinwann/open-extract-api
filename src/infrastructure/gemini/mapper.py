"""Maps Gemini's structured JSON reconstruction into canonical blocks."""

from src.domain.models import BlockProvenance, BoundingBox, DocumentBlock, ProviderPageResult, TableCell, TableData
from src.infrastructure.gemini.schema import GeminiBlock, GeminiPageReconstruction

PROVIDER_NAME = "gemini"


def _convert_table(block: GeminiBlock) -> TableData | None:
    if block.table_rows is None or block.table_columns is None or block.table_cells is None:
        return None
    cells = [
        [TableCell(text=cell.text, is_header=cell.is_header, rowspan=max(1, cell.rowspan), colspan=max(1, cell.colspan)) for cell in row]
        for row in block.table_cells
    ]
    return TableData(rows=block.table_rows, columns=block.table_columns, cells=cells)


def map_gemini_reconstruction(reconstruction: GeminiPageReconstruction, page_number: int, page_width: int, page_height: int) -> ProviderPageResult:
    """Map Gemini's structured page reconstruction into a canonical `ProviderPageResult`.

    Args:
        reconstruction: The parsed structured-output response from Gemini.
        page_number: One-based page number.
        page_width: Rendered page width in pixels.
        page_height: Rendered page height in pixels.

    Returns:
        A normalized provider result with canonical blocks and text.
    """
    blocks: list[DocumentBlock] = []
    text_lines: list[str] = []

    for reading_order, block in enumerate(reconstruction.blocks):
        bbox = None
        if None not in (block.nx0, block.ny0, block.nx1, block.ny1):
            bbox = BoundingBox.from_normalized(block.nx0, block.ny0, block.nx1, block.ny1, page_width, page_height)

        table = _convert_table(block) if block.type == "table" else None

        blocks.append(
            DocumentBlock(
                id=f"gemini_b{reading_order}",
                type=block.type,
                page_number=page_number,
                reading_order=reading_order,
                bbox=bbox,
                text=block.text,
                level=block.level,
                items=block.items,
                table=table,
                provenance=BlockProvenance(provider=PROVIDER_NAME),
            )
        )
        if block.text:
            text_lines.append(block.text)
        elif table is not None:
            text_lines.extend("\t".join(cell.text for cell in row) for row in table.cells)

    return ProviderPageResult(provider=PROVIDER_NAME, blocks=blocks, text="\n".join(text_lines))
