"""Single-page extraction pipeline: render, run the page-extraction graph, annotate, persist.

Provider extraction, quality-gated fallback, and merging are delegated to the
small LangGraph state machine in `src.agents.graph`; this module owns
rendering, Markdown rendering, annotation, and artifact persistence around it.
"""

import time
from pathlib import Path

from langgraph.graph.state import CompiledStateGraph

from src.agents.state import PageExtractionState
from src.core.config import Settings
from src.domain.models import CanonicalPage, PageQuality, ParseOptions, ProcessingInfo
from src.infrastructure.pdf.renderer import render_page
from src.infrastructure.storage.local_runs import RunStorage
from src.rendering.markdown import render_page_markdown
from src.visualization.annotator import annotate_page


class PagePipeline:
    """Processes a single page end-to-end and persists its artifacts."""

    def __init__(self, page_graph: CompiledStateGraph, settings: Settings, *, gemini_available: bool) -> None:
        """Initialize the pipeline with its compiled extraction graph and configuration.

        Args:
            page_graph: The compiled per-page LangGraph (native -> assess ->
                OCR/Gemini fallback -> merge -> validate).
            settings: Application settings (quality thresholds, render scale).
            gemini_available: Whether a usable Gemini API key is configured;
                threaded into graph state so routing never selects Gemini
                when it cannot actually run.
        """
        self._page_graph = page_graph
        self._settings = settings
        self._gemini_available = gemini_available

    async def process(self, storage: RunStorage, pdf_path: Path, page_number: int, *, options: ParseOptions) -> CanonicalPage:
        """Run the full pipeline for one page and write its local artifacts.

        Args:
            storage: Run storage for this page's artifact paths.
            pdf_path: Path to the source PDF.
            page_number: One-based page number to process.
            options: Parse options (fallback toggles, bbox drawing, quality threshold).

        Returns:
            The fully processed canonical page.
        """
        start = time.monotonic()
        rendered = render_page(pdf_path, page_number, storage.page_png(page_number), self._settings.page_render_scale)

        initial_state: PageExtractionState = {
            "run_id": storage.run_id,
            "page_number": page_number,
            "pdf_path": str(pdf_path),
            "page_image_path": str(rendered.image_path),
            "rendered_width": rendered.width,
            "rendered_height": rendered.height,
            "enable_ocr_fallback": options.enable_ocr_fallback,
            "enable_gemini_fallback": options.enable_gemini_fallback,
            "gemini_available": self._gemini_available,
            "native_quality_threshold": options.quality_threshold or self._settings.doc_native_quality_threshold,
            "ocr_quality_threshold": self._settings.ocr_quality_threshold,
            "native_result": None,
            "native_quality": None,
            "ocr_result": None,
            "ocr_quality": None,
            "vlm_result": None,
            "final_result": None,
            "final_quality": None,
            "final_processing": None,
            "agent_steps": [],
            "warnings": [],
            "errors": [],
        }
        result_state = await self._page_graph.ainvoke(initial_state)

        final_result = result_state["final_result"]
        quality = PageQuality(**result_state["final_quality"])
        processing = ProcessingInfo(**result_state["final_processing"])
        markdown = render_page_markdown(final_result.blocks)

        annotated_image_url = None
        if options.draw_bounding_boxes:
            annotate_page(rendered.image_path, final_result.blocks, storage.annotated_png(page_number))
            annotated_image_url = f"/v1/runs/{storage.run_id}/pages/{page_number}/annotated.png"

        raw_image_url = f"/v1/runs/{storage.run_id}/pages/{page_number}/page.png"
        duration_ms = int((time.monotonic() - start) * 1000)

        page = CanonicalPage(
            page_number=page_number,
            width=rendered.width,
            height=rendered.height,
            markdown=markdown,
            text=final_result.text,
            blocks=final_result.blocks,
            quality=quality,
            processing=processing,
            annotated_image_url=annotated_image_url,
            raw_image_url=raw_image_url,
            duration_ms=duration_ms,
        )

        storage.ensure_page_dir(page_number)
        storage.page_json(page_number).write_text(page.model_dump_json(indent=2), encoding="utf-8")
        storage.page_md(page_number).write_text(page.markdown, encoding="utf-8")

        return page
