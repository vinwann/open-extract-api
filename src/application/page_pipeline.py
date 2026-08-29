"""Single-page extraction pipeline: render, extract, assess, render, annotate, persist.

Phases E/F/G (quality-routed OCR fallback and Docling/OCR merge) and Phase I
(Gemini fallback) are not wired in yet; the quality gate runs and is reported
so the frontend can already show quality/fallback-reason metadata, but every
page currently uses the native (Docling) result regardless of its score.
"""

import time
from pathlib import Path

from src.core.config import Settings
from src.domain.interfaces import NativePageExtractor
from src.domain.models import CanonicalPage, PageQuality, ProcessingInfo
from src.domain.quality import assess_quality
from src.infrastructure.pdf.renderer import render_page
from src.infrastructure.storage.local_runs import RunStorage
from src.rendering.markdown import render_page_markdown
from src.visualization.annotator import annotate_page


class PagePipeline:
    """Processes a single page end-to-end and persists its artifacts."""

    def __init__(self, native_extractor: NativePageExtractor, settings: Settings) -> None:
        """Initialize the pipeline with its extractor and configuration.

        Args:
            native_extractor: The native (Docling) page extractor to use.
            settings: Application settings (quality thresholds, render scale).
        """
        self._native_extractor = native_extractor
        self._settings = settings

    async def process(
        self,
        storage: RunStorage,
        pdf_path: Path,
        page_number: int,
        *,
        draw_bounding_boxes: bool,
        quality_threshold: float | None,
    ) -> CanonicalPage:
        """Run the full pipeline for one page and write its local artifacts.

        Args:
            storage: Run storage for this page's artifact paths.
            pdf_path: Path to the source PDF.
            page_number: One-based page number to process.
            draw_bounding_boxes: Whether to render an annotated preview image.
            quality_threshold: Override for the native-quality acceptance
                threshold; falls back to the configured default when None.

        Returns:
            The fully processed canonical page.
        """
        start = time.monotonic()
        threshold = quality_threshold if quality_threshold is not None else self._settings.doc_native_quality_threshold

        rendered = render_page(pdf_path, page_number, storage.page_png(page_number), self._settings.page_render_scale)

        provider_result = await self._native_extractor.extract_page(
            pdf_path=pdf_path,
            page_number=page_number,
            page_image_path=rendered.image_path,
        )
        assessment = assess_quality(provider_result, threshold=threshold)
        quality = PageQuality(score=assessment.score, status=assessment.status, reasons=assessment.reasons)

        markdown = render_page_markdown(provider_result.blocks)

        annotated_image_url = None
        if draw_bounding_boxes:
            annotate_page(rendered.image_path, provider_result.blocks, storage.annotated_png(page_number))
            annotated_image_url = f"/v1/runs/{storage.run_id}/pages/{page_number}/annotated.png"

        raw_image_url = f"/v1/runs/{storage.run_id}/pages/{page_number}/page.png"
        duration_ms = int((time.monotonic() - start) * 1000)

        page = CanonicalPage(
            page_number=page_number,
            width=rendered.width,
            height=rendered.height,
            markdown=markdown,
            text=provider_result.text,
            blocks=provider_result.blocks,
            quality=quality,
            processing=ProcessingInfo(native_parser=provider_result.provider, native_used=True, ocr_used=False, vlm_used=False),
            annotated_image_url=annotated_image_url,
            raw_image_url=raw_image_url,
            duration_ms=duration_ms,
        )

        storage.ensure_page_dir(page_number)
        storage.page_json(page_number).write_text(page.model_dump_json(indent=2), encoding="utf-8")
        storage.page_md(page_number).write_text(page.markdown, encoding="utf-8")

        return page
