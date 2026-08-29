"""Tests for the central Markdown renderer."""

from src.domain.models import BlockProvenance, DocumentBlock, TableCell, TableData
from src.rendering.markdown import render_page_markdown

_PROV = BlockProvenance(provider="docling")


def _block(**kwargs) -> DocumentBlock:
    defaults = {"id": "b0", "page_number": 1, "reading_order": 0, "provenance": _PROV}
    defaults.update(kwargs)
    return DocumentBlock(**defaults)


def test_heading_renders_with_hash_prefix() -> None:
    block = _block(type="heading", level=2, text="Bank Information")
    assert render_page_markdown([block]) == "## Bank Information"


def test_paragraph_renders_as_plain_text() -> None:
    block = _block(type="paragraph", text="Please use the following banking details.")
    assert render_page_markdown([block]) == "Please use the following banking details."


def test_list_renders_bulleted_items() -> None:
    block = _block(type="list", items=["Item one", "Item two"])
    assert render_page_markdown([block]) == "- Item one\n- Item two"


def test_reading_order_is_respected_regardless_of_input_order() -> None:
    heading = _block(id="b1", type="heading", level=1, text="Title", reading_order=0)
    paragraph = _block(id="b2", type="paragraph", text="Body text.", reading_order=1)

    assert render_page_markdown([paragraph, heading]) == "# Title\n\nBody text."


def test_table_block_renders_as_html_table() -> None:
    table = TableData(rows=1, columns=2, cells=[[TableCell(text="Name of Bank:"), TableCell(text="")]])
    block = _block(type="table", table=table)
    markdown = render_page_markdown([block])
    assert markdown == "<table>\n<tr><td>Name of Bank:</td><td></td></tr>\n</table>"


def test_blank_blocks_are_dropped_and_blank_lines_collapsed() -> None:
    heading = _block(id="b1", type="heading", level=1, text="Title", reading_order=0)
    empty_paragraph = _block(id="b2", type="paragraph", text="   ", reading_order=1)
    paragraph = _block(id="b3", type="paragraph", text="Body.", reading_order=2)

    assert render_page_markdown([heading, empty_paragraph, paragraph]) == "# Title\n\nBody."
