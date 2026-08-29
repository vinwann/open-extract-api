"""Central Markdown renderer.

All providers (Docling, Unlimited OCR, Gemini) map into the same canonical
blocks; this module is the only place that turns those blocks into final
Markdown, so output format never depends on which provider produced a block.
"""

import re

from src.domain.models import DocumentBlock
from src.rendering.html_table import render_table

_REPEATED_BLANK_LINES = re.compile(r"\n{3,}")


def _render_block(block: DocumentBlock) -> str:
    match block.type:
        case "heading":
            level = block.level or 1
            level = max(1, min(6, level))
            return f"{'#' * level} {(block.text or '').strip()}"
        case "paragraph":
            return (block.text or "").strip()
        case "list":
            items = block.items or ([block.text] if block.text else [])
            return "\n".join(f"- {item.strip()}" for item in items if item and item.strip())
        case "table":
            return render_table(block.table) if block.table is not None else ""
        case "figure":
            return (block.text or "").strip()
        case "key_value":
            return (block.text or "").strip()
        case _:
            return (block.text or "").strip()


def render_page_markdown(blocks: list[DocumentBlock]) -> str:
    """Render a page's canonical blocks into a single Markdown string.

    Blocks are processed in ``reading_order``. One blank line separates each
    top-level block, repeated blank lines are collapsed, trailing spaces are
    trimmed, and newlines are normalized to a single LF character. Text is never invented.

    Args:
        blocks: The page's canonical blocks, in any order.

    Returns:
        The page's Markdown representation.
    """
    ordered_blocks = sorted(blocks, key=lambda b: b.reading_order)
    rendered = [rendered_block for block in ordered_blocks if (rendered_block := _render_block(block))]

    markdown = "\n\n".join(rendered)
    markdown = markdown.replace("\r\n", "\n").replace("\r", "\n")
    markdown = _REPEATED_BLANK_LINES.sub("\n\n", markdown)
    lines = [line.rstrip() for line in markdown.split("\n")]
    return "\n".join(lines).strip()
