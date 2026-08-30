"""Canonical page/document models shared by all extraction providers.

Every provider (Docling, Unlimited OCR, Gemini) maps its raw output into these
models before the result reaches the Markdown renderer, the annotator, or the
frontend. Raw provider payloads must never cross that boundary.
"""

from typing import Literal

from pydantic import BaseModel, Field

BlockType = Literal["heading", "paragraph", "list", "table", "figure", "key_value"]


class BoundingBox(BaseModel):
    """A block's location in rendered-page pixel space, top-left origin.

    ``x0/y0/x1/y1`` are pixel coordinates on the rendered page PNG. ``nx0..ny1``
    are the same box normalized to the page width/height, always within
    ``[0.0, 1.0]``.
    """

    x0: float
    y0: float
    x1: float
    y1: float
    nx0: float
    ny0: float
    nx1: float
    ny1: float

    @classmethod
    def from_pixels(cls, x0: float, y0: float, x1: float, y1: float, page_width: float, page_height: float) -> "BoundingBox":
        """Build a bounding box from pixel coordinates, deriving normalized fields.

        Args:
            x0: Left edge in pixels.
            y0: Top edge in pixels.
            x1: Right edge in pixels.
            y1: Bottom edge in pixels.
            page_width: Rendered page width in pixels.
            page_height: Rendered page height in pixels.

        Returns:
            A BoundingBox with normalized coordinates clamped to [0, 1].
        """
        width = page_width or 1.0
        height = page_height or 1.0
        return cls(
            x0=x0,
            y0=y0,
            x1=x1,
            y1=y1,
            nx0=_clamp01(x0 / width),
            ny0=_clamp01(y0 / height),
            nx1=_clamp01(x1 / width),
            ny1=_clamp01(y1 / height),
        )

    @classmethod
    def from_normalized(cls, nx0: float, ny0: float, nx1: float, ny1: float, page_width: float, page_height: float) -> "BoundingBox":
        """Build a bounding box from normalized [0, 1] coordinates, deriving pixel fields.

        Used for providers (e.g. Gemini) that report bounding boxes as
        fractions of the page rather than pixels.

        Args:
            nx0: Left edge as a fraction of page width.
            ny0: Top edge as a fraction of page height.
            nx1: Right edge as a fraction of page width.
            ny1: Bottom edge as a fraction of page height.
            page_width: Rendered page width in pixels.
            page_height: Rendered page height in pixels.

        Returns:
            A BoundingBox with pixel coordinates derived from the normalized ones.
        """
        clamped_nx0, clamped_ny0 = _clamp01(nx0), _clamp01(ny0)
        clamped_nx1, clamped_ny1 = _clamp01(nx1), _clamp01(ny1)
        return cls(
            x0=clamped_nx0 * page_width,
            y0=clamped_ny0 * page_height,
            x1=clamped_nx1 * page_width,
            y1=clamped_ny1 * page_height,
            nx0=clamped_nx0,
            ny0=clamped_ny0,
            nx1=clamped_nx1,
            ny1=clamped_ny1,
        )


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


class BlockProvenance(BaseModel):
    """Records which provider(s) produced a block."""

    provider: str
    confidence: float | None = None
    sources: list[str] | None = None


class TextStyle(BaseModel):
    """Optional inline text styling hints."""

    bold: bool = False
    italic: bool = False


class TableCell(BaseModel):
    """A single cell within a table block."""

    text: str = ""
    is_header: bool = False
    rowspan: int = 1
    colspan: int = 1


class TableData(BaseModel):
    """Structured table geometry, rendered to HTML centrally."""

    rows: int
    columns: int
    cells: list[list[TableCell]] = Field(default_factory=list)


class DocumentBlock(BaseModel):
    """A single canonical content block on a page."""

    id: str
    type: BlockType
    page_number: int
    reading_order: int
    bbox: BoundingBox | None = None
    text: str | None = None
    style: TextStyle | None = None
    level: int | None = None
    items: list[str] | None = None
    table: TableData | None = None
    confidence: float | None = None
    provenance: BlockProvenance


class PageQuality(BaseModel):
    """Deterministic quality assessment for a single page extraction attempt."""

    score: float
    status: Literal["accepted", "fallback", "failed"]
    reasons: list[str] = Field(default_factory=list)


class ProcessingInfo(BaseModel):
    """Which providers ran and were ultimately used for a page."""

    native_parser: str | None = None
    native_used: bool = False
    ocr_used: bool = False
    vlm_used: bool = False


class CanonicalPage(BaseModel):
    """The fully processed, provider-agnostic result for one page."""

    page_number: int
    width: int
    height: int
    markdown: str
    text: str
    blocks: list[DocumentBlock] = Field(default_factory=list)
    quality: PageQuality
    processing: ProcessingInfo
    annotated_image_url: str | None = None
    raw_image_url: str | None = None
    duration_ms: int | None = None


class ProviderPageResult(BaseModel):
    """Raw-ish, already-normalized-shape result returned by a provider adapter.

    Providers still return canonical DocumentBlock/TableData shapes here; what
    is "raw" is that quality has not yet been assessed and no Markdown has
    been rendered.
    """

    provider: str
    blocks: list[DocumentBlock] = Field(default_factory=list)
    text: str = ""
    confidence: float | None = None
    warnings: list[str] = Field(default_factory=list)


class ParseOptions(BaseModel):
    """Options controlling a single parse run."""

    enable_ocr_fallback: bool = True
    enable_gemini_fallback: bool = True
    draw_bounding_boxes: bool = True
    first_page: int | None = None
    last_page: int | None = None
    quality_threshold: float | None = None


AgentToolName = Literal["docling_extract_page", "unlimited_ocr_extract_page", "accept_docling_result", "reconstruct_page", "finish_best_effort"]


class AgentDecision(BaseModel):
    """The document extraction orchestrator's next tool/action decision."""

    tool_name: AgentToolName
    content_makes_sense: bool = False
    score: float = 0.0
    reasons: list[str] = Field(default_factory=list)
