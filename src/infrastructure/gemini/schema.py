"""Structured-output schema requested from Gemini.

Kept deliberately flat (compared to the full canonical `DocumentBlock`) so the
generated JSON schema stays simple and reliable. Bounding boxes are optional
and normalized (0..1) since a VLM's spatial grounding is best-effort, not
pixel-exact like Docling's.
"""

from typing import Literal

from pydantic import BaseModel


class GeminiTableCell(BaseModel):
    """One table cell as reported by Gemini."""

    text: str = ""
    is_header: bool = False
    rowspan: int = 1
    colspan: int = 1


class GeminiBlock(BaseModel):
    """One content block as reported by Gemini."""

    type: Literal["heading", "paragraph", "list", "table", "figure", "key_value"]
    text: str | None = None
    level: int | None = None
    items: list[str] | None = None
    table_rows: int | None = None
    table_columns: int | None = None
    table_cells: list[list[GeminiTableCell]] | None = None
    nx0: float | None = None
    ny0: float | None = None
    nx1: float | None = None
    ny1: float | None = None


class GeminiPageReconstruction(BaseModel):
    """The full structured response requested for one page."""

    blocks: list[GeminiBlock]


class GeminiQualityVerdict(BaseModel):
    """Gemini's verdict on whether a provider extraction matches the page image."""

    content_makes_sense: bool
    score: float
    reasons: list[str]
