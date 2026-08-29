"""HTML escaping helpers used by the centralized renderer."""

from html import escape


def escape_html(text: str | None) -> str:
    """Escape text for safe inclusion inside HTML table cells.

    Args:
        text: Raw text, or None.

    Returns:
        HTML-escaped text, or an empty string if text is None.
    """
    if not text:
        return ""
    return escape(text, quote=True)
