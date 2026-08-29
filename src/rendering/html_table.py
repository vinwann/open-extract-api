"""Central HTML table renderer.

Providers return structured `TableData` (rows/columns/cells); this module is
the only place that turns that structure into final HTML. Blank cells stay
blank, row/column order is preserved, and rowspan/colspan are supported.
"""

from src.domain.models import TableCell, TableData
from src.rendering.escaping import escape_html


def render_cell(cell: TableCell) -> str:
    """Render a single table cell to an HTML `<td>`/`<th>` tag.

    Args:
        cell: The cell to render.

    Returns:
        An HTML string for the cell, e.g. ``<td>Name of Bank:</td>``.
    """
    tag = "th" if cell.is_header else "td"
    attrs = ""
    if cell.rowspan > 1:
        attrs += f' rowspan="{cell.rowspan}"'
    if cell.colspan > 1:
        attrs += f' colspan="{cell.colspan}"'
    return f"<{tag}{attrs}>{escape_html(cell.text)}</{tag}>"


def render_table(table: TableData) -> str:
    """Render a canonical table to an HTML `<table>` block.

    Args:
        table: Structured table geometry (rows, columns, cells).

    Returns:
        A multi-line HTML string starting with ``<table>`` and ending with
        ``</table>``, with one ``<tr>`` per row.
    """
    lines = ["<table>"]
    for row in table.cells:
        cells_html = "".join(render_cell(cell) for cell in row)
        lines.append(f"<tr>{cells_html}</tr>")
    lines.append("</table>")
    return "\n".join(lines)
