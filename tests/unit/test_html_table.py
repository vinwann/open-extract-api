"""Tests for the central HTML table renderer."""

from src.domain.models import TableCell, TableData
from src.rendering.html_table import render_table


def test_render_table_bank_form_preserves_blank_cells() -> None:
    """Mandatory table test: blank cells stay blank and labels repeat, per spec section 53."""
    rows = [
        ["Name of Bank:", ""],
        ["ABA Number:", ""],
        ["Account Name:", ""],
        ["Account Number:", ""],
        ["For Further Credit To:", ""],
        ["Account Name:", ""],
        ["Account Number:", ""],
    ]
    table = TableData(rows=len(rows), columns=2, cells=[[TableCell(text=label), TableCell(text=value)] for label, value in rows])

    assert (
        render_table(table)
        == """<table>
<tr><td>Name of Bank:</td><td></td></tr>
<tr><td>ABA Number:</td><td></td></tr>
<tr><td>Account Name:</td><td></td></tr>
<tr><td>Account Number:</td><td></td></tr>
<tr><td>For Further Credit To:</td><td></td></tr>
<tr><td>Account Name:</td><td></td></tr>
<tr><td>Account Number:</td><td></td></tr>
</table>"""
    )


def test_render_table_empty_cells() -> None:
    """A table with no cells renders as an empty table shell."""
    table = TableData(rows=0, columns=0, cells=[])
    assert render_table(table) == "<table>\n</table>"


def test_render_table_rowspan_and_colspan() -> None:
    """Header cells with rowspan/colspan render with the correct attributes."""
    header_row = [TableCell(text="Item", is_header=True, rowspan=2), TableCell(text="Amount", is_header=True, colspan=2)]
    sub_header_row = [TableCell(text="USD", is_header=True), TableCell(text="LKR", is_header=True)]
    data_row = [TableCell(text="Service A"), TableCell(text="100.00"), TableCell(text="")]
    table = TableData(rows=3, columns=3, cells=[header_row, sub_header_row, data_row])

    html = render_table(table)
    assert '<th rowspan="2">Item</th>' in html
    assert '<th colspan="2">Amount</th>' in html
    assert "<td>Service A</td><td>100.00</td><td></td>" in html


def test_render_table_escapes_html_special_characters() -> None:
    """Cell text with HTML-sensitive characters is escaped, not injected."""
    table = TableData(rows=1, columns=1, cells=[[TableCell(text='<script>alert(1)</script> & "quoted"')]])
    html = render_table(table)
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert "&amp;" in html
