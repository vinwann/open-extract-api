"""NDJSON streaming event models for POST /v1/parse/stream.

Each event is serialized as one JSON object per line. All events carry a
``type`` discriminator so the frontend can dispatch on it.
"""

from typing import Literal

from pydantic import BaseModel

from src.domain.models import CanonicalPage


class RunStartedEvent(BaseModel):
    """Emitted once a run has been created and the page count is known."""

    type: Literal["run_started"] = "run_started"
    run_id: str
    filename: str
    page_count: int


class PageStartedEvent(BaseModel):
    """Emitted immediately before a page begins processing."""

    type: Literal["page_started"] = "page_started"
    run_id: str
    page_number: int


class PageCompletedEvent(BaseModel):
    """Emitted when a page has finished processing successfully."""

    type: Literal["page_completed"] = "page_completed"
    run_id: str
    page_number: int
    width: int
    height: int
    markdown: str
    text: str
    blocks: list[dict]
    quality: dict
    processing: dict
    annotated_image_url: str | None
    raw_image_url: str | None
    duration_ms: int | None

    @classmethod
    def from_canonical_page(cls, run_id: str, page: CanonicalPage) -> "PageCompletedEvent":
        """Build a streaming event from a fully processed canonical page.

        Args:
            run_id: Identifier of the run the page belongs to.
            page: The processed canonical page.

        Returns:
            A PageCompletedEvent ready to serialize to NDJSON.
        """
        return cls(
            run_id=run_id,
            page_number=page.page_number,
            width=page.width,
            height=page.height,
            markdown=page.markdown,
            text=page.text,
            blocks=[block.model_dump() for block in page.blocks],
            quality=page.quality.model_dump(),
            processing=page.processing.model_dump(),
            annotated_image_url=page.annotated_image_url,
            raw_image_url=page.raw_image_url,
            duration_ms=page.duration_ms,
        )


class PageErrorDetail(BaseModel):
    """Machine-readable error detail for a page-level failure."""

    code: str
    message: str


class PageFailedEvent(BaseModel):
    """Emitted when a single page fails; other pages continue processing."""

    type: Literal["page_failed"] = "page_failed"
    run_id: str
    page_number: int
    error: PageErrorDetail


class RunFailedEvent(BaseModel):
    """Emitted when an error affects the whole document, ending the run."""

    type: Literal["run_failed"] = "run_failed"
    run_id: str
    error: PageErrorDetail


class RunCompletedEvent(BaseModel):
    """Emitted once every page has been attempted."""

    type: Literal["run_completed"] = "run_completed"
    run_id: str
    page_count: int
    pages_completed: int
    pages_failed: int
    duration_ms: int


StreamEvent = RunStartedEvent | PageStartedEvent | PageCompletedEvent | PageFailedEvent | RunFailedEvent | RunCompletedEvent
