"""Maps a Docling `DoclingDocument` page into canonical blocks.

Docling bounding boxes are in PDF points with a bottom-left origin; this
module converts them into the canonical top-left-origin pixel space that
matches the rendered page PNG, using the exact page size Docling reports.
"""

from docling_core.types.doc.base import BoundingBox as DoclingBoundingBox, Size
from docling_core.types.doc.document import DoclingDocument, SectionHeaderItem, TableItem, TextItem
from docling_core.types.doc.labels import DocItemLabel

from src.domain.models import BlockProvenance, BlockType, BoundingBox, DocumentBlock, ProviderPageResult, TableCell, TableData

_HEADING_LABELS = {DocItemLabel.TITLE, DocItemLabel.SECTION_HEADER}
_PARAGRAPH_LABELS = {
    DocItemLabel.TEXT,
    DocItemLabel.PARAGRAPH,
    DocItemLabel.CAPTION,
    DocItemLabel.FOOTNOTE,
    DocItemLabel.CODE,
    DocItemLabel.FORMULA,
    DocItemLabel.REFERENCE,
    DocItemLabel.HANDWRITTEN_TEXT,
    DocItemLabel.PAGE_HEADER,
    DocItemLabel.PAGE_FOOTER,
}
_LIST_LABELS = {DocItemLabel.LIST_ITEM}
_FIGURE_LABELS = {DocItemLabel.PICTURE, DocItemLabel.CHART}
_KEY_VALUE_LABELS = {
    DocItemLabel.FIELD_KEY,
    DocItemLabel.FIELD_VALUE,
    DocItemLabel.FIELD_ITEM,
    DocItemLabel.FIELD_HEADING,
    DocItemLabel.FIELD_HINT,
}

PROVIDER_NAME = "docling"


def _label_to_block_type(label: DocItemLabel) -> BlockType | None:
    if label in _HEADING_LABELS:
        return "heading"
    if label in _PARAGRAPH_LABELS:
        return "paragraph"
    if label in _LIST_LABELS:
        return "list"
    if label in _FIGURE_LABELS:
        return "figure"
    if label in _KEY_VALUE_LABELS:
        return "key_value"
    return None


def _convert_bbox(bbox: DoclingBoundingBox, page_size: Size, rendered_width: int, rendered_height: int) -> BoundingBox:
    top_left = bbox.to_top_left_origin(page_height=page_size.height)
    pixel = top_left.scale_to_size(old_size=page_size, new_size=Size(width=rendered_width, height=rendered_height))
    return BoundingBox.from_pixels(pixel.l, pixel.t, pixel.r, pixel.b, rendered_width, rendered_height)


def _build_table_grid(item: TableItem) -> TableData:
    num_rows = item.data.num_rows
    num_cols = item.data.num_cols
    top_left_cells: dict[tuple[int, int], TableCell] = {}
    covered: set[tuple[int, int]] = set()

    for cell in item.data.table_cells:
        row_span = max(1, cell.row_span)
        col_span = max(1, cell.col_span)
        start_row = cell.start_row_offset_idx
        start_col = cell.start_col_offset_idx
        top_left_cells[start_row, start_col] = TableCell(
            text=cell.text or "",
            is_header=bool(cell.column_header or cell.row_header),
            rowspan=row_span,
            colspan=col_span,
        )
        for row_offset in range(row_span):
            for col_offset in range(col_span):
                covered.add((start_row + row_offset, start_col + col_offset))

    grid: list[list[TableCell]] = []
    for row in range(num_rows):
        row_cells: list[TableCell] = []
        for col in range(num_cols):
            if (row, col) in top_left_cells:
                row_cells.append(top_left_cells[row, col])
            elif (row, col) not in covered:
                row_cells.append(TableCell())
        grid.append(row_cells)

    return TableData(rows=num_rows, columns=num_cols, cells=grid)


def map_docling_page(document: DoclingDocument, page_number: int, rendered_width: int, rendered_height: int) -> ProviderPageResult:
    """Map one page of a Docling document into a canonical `ProviderPageResult`.

    Args:
        document: The full Docling document (may span multiple pages).
        page_number: One-based page number to extract blocks for.
        rendered_width: Width in pixels of the rendered page PNG.
        rendered_height: Height in pixels of the rendered page PNG.

    Returns:
        A normalized provider result containing only this page's blocks.
    """
    page_item = document.pages.get(page_number)
    page_size = page_item.size if page_item is not None else Size(width=rendered_width, height=rendered_height)

    blocks: list[DocumentBlock] = []
    text_lines: list[str] = []
    reading_order = 0

    for item, _level in document.iterate_items(page_no=page_number):
        provenance_entries = [p for p in getattr(item, "prov", []) if p.page_no == page_number]
        bbox = _convert_bbox(provenance_entries[0].bbox, page_size, rendered_width, rendered_height) if provenance_entries else None

        if isinstance(item, TableItem):
            table = _build_table_grid(item)
            blocks.append(
                DocumentBlock(
                    id=f"p{page_number}_b{reading_order}",
                    type="table",
                    page_number=page_number,
                    reading_order=reading_order,
                    bbox=bbox,
                    table=table,
                    provenance=BlockProvenance(provider=PROVIDER_NAME),
                )
            )
            for row in table.cells:
                text_lines.append("\t".join(cell.text for cell in row))
            reading_order += 1
            continue

        label = getattr(item, "label", None)
        block_type = _label_to_block_type(label) if label is not None else None
        if block_type is None:
            continue

        item_text = item.text if isinstance(item, TextItem) else None
        if block_type != "figure" and not (item_text and item_text.strip()):
            continue

        level = item.level if isinstance(item, SectionHeaderItem) else (1 if label == DocItemLabel.TITLE else None)

        blocks.append(
            DocumentBlock(
                id=f"p{page_number}_b{reading_order}",
                type=block_type,
                page_number=page_number,
                reading_order=reading_order,
                bbox=bbox,
                text=item_text,
                level=level,
                items=[item_text] if block_type == "list" and item_text else None,
                provenance=BlockProvenance(provider=PROVIDER_NAME),
            )
        )
        if item_text:
            text_lines.append(item_text)
        reading_order += 1

    return ProviderPageResult(provider=PROVIDER_NAME, blocks=blocks, text="\n".join(text_lines))
