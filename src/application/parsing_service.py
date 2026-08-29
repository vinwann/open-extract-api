"""Top-level page-by-page PDF parsing orchestration.

Owns run lifecycle (directory creation, page iteration, artifact assembly)
and emits streaming events as each page completes. Route handlers only turn
these events into NDJSON lines; all orchestration logic lives here.
"""

import json
import time
from collections.abc import AsyncIterator

from src.application.page_pipeline import PagePipeline
from src.core.config import Settings
from src.core.exceptions import PageExtractionError
from src.domain.events import (
    PageCompletedEvent,
    PageErrorDetail,
    PageFailedEvent,
    PageStartedEvent,
    RunCompletedEvent,
    RunStartedEvent,
    StreamEvent,
)
from src.domain.models import CanonicalPage, ParseOptions
from src.infrastructure.pdf.inspector import get_page_count
from src.infrastructure.storage.local_runs import RunStorage, generate_run_id


class PDFParsingService:
    """Processes an uploaded PDF page by page, streaming results as they finish."""

    def __init__(self, page_pipeline: PagePipeline, settings: Settings) -> None:
        """Initialize the service.

        Args:
            page_pipeline: The single-page pipeline used to process each page.
            settings: Application settings (run storage location, page caps).
        """
        self._page_pipeline = page_pipeline
        self._settings = settings

    async def process_pdf(self, pdf_bytes: bytes, filename: str, options: ParseOptions) -> AsyncIterator[StreamEvent]:
        """Process an uploaded PDF, yielding one streaming event per milestone.

        Args:
            pdf_bytes: Raw uploaded PDF bytes.
            filename: Original uploaded filename, for display only.
            options: Parse options (fallback toggles, bbox drawing, page range).

        Yields:
            Streaming events: run_started, page_started/page_completed or
            page_failed per page, then run_completed.
        """
        run_id = generate_run_id()
        storage = RunStorage(self._settings.run_data_dir, run_id)
        storage.create()
        pdf_path = storage.save_upload(pdf_bytes)

        run_start = time.monotonic()
        total_pages = get_page_count(pdf_path)
        first_page = options.first_page or 1
        last_page = min(options.last_page or total_pages, total_pages, self._settings.max_pdf_pages)

        page_numbers = list(range(first_page, last_page + 1))
        yield RunStartedEvent(run_id=run_id, filename=filename, page_count=len(page_numbers))

        completed_pages: list[CanonicalPage] = []
        pages_failed = 0

        for page_number in page_numbers:
            yield PageStartedEvent(run_id=run_id, page_number=page_number)
            try:
                page = await self._page_pipeline.process(
                    storage,
                    pdf_path,
                    page_number,
                    draw_bounding_boxes=options.draw_bounding_boxes,
                    quality_threshold=options.quality_threshold,
                )
            except PageExtractionError as exc:
                pages_failed += 1
                yield PageFailedEvent(run_id=run_id, page_number=page_number, error=PageErrorDetail(code=exc.code, message=exc.message))
                continue

            completed_pages.append(page)
            yield PageCompletedEvent.from_canonical_page(run_id, page)

        self._assemble_document(storage, completed_pages)

        duration_ms = int((time.monotonic() - run_start) * 1000)
        yield RunCompletedEvent(
            run_id=run_id,
            page_count=len(page_numbers),
            pages_completed=len(completed_pages),
            pages_failed=pages_failed,
            duration_ms=duration_ms,
        )

    @staticmethod
    def _assemble_document(storage: RunStorage, pages: list[CanonicalPage]) -> None:
        document_markdown = "\n\n".join(page.markdown for page in pages if page.markdown)
        storage.document_md.write_text(document_markdown, encoding="utf-8")

        result = {"run_id": storage.run_id, "pages": [page.model_dump() for page in pages]}
        storage.result_json.write_text(json.dumps(result, indent=2), encoding="utf-8")
