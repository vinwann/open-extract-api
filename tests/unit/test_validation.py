"""Tests for deterministic page-block validation."""

from src.domain.models import BlockProvenance, BoundingBox, DocumentBlock, TableCell, TableData
from src.domain.validation import validate_blocks

_PROV = BlockProvenance(provider="docling")


def test_valid_page_has_no_warnings() -> None:
    bbox = BoundingBox.from_pixels(0, 0, 10, 10, 100, 100)
    blocks = [
        DocumentBlock(id="b0", type="heading", page_number=1, reading_order=0, bbox=bbox, text="Title", provenance=_PROV),
        DocumentBlock(id="b1", type="paragraph", page_number=1, reading_order=1, bbox=bbox, text="Body", provenance=_PROV),
    ]
    assert validate_blocks(blocks) == []


def test_duplicate_reading_order_is_flagged() -> None:
    blocks = [
        DocumentBlock(id="b0", type="paragraph", page_number=1, reading_order=0, text="a", provenance=_PROV),
        DocumentBlock(id="b1", type="paragraph", page_number=1, reading_order=0, text="b", provenance=_PROV),
    ]
    warnings = validate_blocks(blocks)
    assert any("duplicate reading_order" in warning for warning in warnings)


def test_invalid_page_number_is_flagged() -> None:
    blocks = [DocumentBlock(id="b0", type="paragraph", page_number=0, reading_order=0, text="a", provenance=_PROV)]
    warnings = validate_blocks(blocks)
    assert any("invalid page_number" in warning for warning in warnings)


def test_inverted_bbox_is_flagged() -> None:
    bad_bbox = BoundingBox(x0=50, y0=50, x1=10, y1=10, nx0=0.5, ny0=0.5, nx1=0.1, ny1=0.1)
    blocks = [DocumentBlock(id="b0", type="paragraph", page_number=1, reading_order=0, bbox=bad_bbox, text="a", provenance=_PROV)]
    warnings = validate_blocks(blocks)
    assert any("inverted edges" in warning for warning in warnings)


def test_invalid_rowspan_is_flagged() -> None:
    table = TableData(rows=1, columns=1, cells=[[TableCell(text="a", rowspan=0)]])
    blocks = [DocumentBlock(id="b0", type="table", page_number=1, reading_order=0, table=table, provenance=_PROV)]
    warnings = validate_blocks(blocks)
    assert any("rowspan/colspan < 1" in warning for warning in warnings)
