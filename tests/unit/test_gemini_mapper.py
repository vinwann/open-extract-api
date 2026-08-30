"""Tests for mapping Gemini's structured reconstruction into canonical blocks."""

from src.infrastructure.gemini.mapper import map_gemini_reconstruction
from src.infrastructure.gemini.schema import GeminiBlock, GeminiPageReconstruction, GeminiTableCell


def test_map_gemini_reconstruction_maps_heading_and_paragraph() -> None:
    reconstruction = GeminiPageReconstruction(
        blocks=[
            GeminiBlock(type="heading", text="Title", level=1),
            GeminiBlock(type="paragraph", text="Body text."),
        ]
    )

    result = map_gemini_reconstruction(reconstruction, page_number=3, page_width=1000, page_height=2000)

    assert result.provider == "gemini"
    assert [b.type for b in result.blocks] == ["heading", "paragraph"]
    assert result.blocks[0].level == 1
    assert all(b.page_number == 3 for b in result.blocks)
    assert result.text == "Title\nBody text."


def test_map_gemini_reconstruction_converts_normalized_bbox_to_pixels() -> None:
    reconstruction = GeminiPageReconstruction(blocks=[GeminiBlock(type="paragraph", text="hi", nx0=0.1, ny0=0.2, nx1=0.3, ny1=0.4)])

    result = map_gemini_reconstruction(reconstruction, page_number=1, page_width=1000, page_height=500)

    bbox = result.blocks[0].bbox
    assert bbox is not None
    assert bbox.x0 == 100
    assert bbox.y0 == 100
    assert bbox.x1 == 300
    assert bbox.y1 == 200


def test_map_gemini_reconstruction_omits_bbox_when_not_provided() -> None:
    reconstruction = GeminiPageReconstruction(blocks=[GeminiBlock(type="paragraph", text="hi")])

    result = map_gemini_reconstruction(reconstruction, page_number=1, page_width=1000, page_height=500)

    assert result.blocks[0].bbox is None


def test_map_gemini_reconstruction_converts_table() -> None:
    reconstruction = GeminiPageReconstruction(
        blocks=[
            GeminiBlock(
                type="table",
                table_rows=1,
                table_columns=2,
                table_cells=[[GeminiTableCell(text="Name:"), GeminiTableCell(text="")]],
            )
        ]
    )

    result = map_gemini_reconstruction(reconstruction, page_number=1, page_width=1000, page_height=500)

    table = result.blocks[0].table
    assert table.rows == 1
    assert table.columns == 2
    assert table.cells[0][0].text == "Name:"
    assert table.cells[0][1].text == ""
