"""Gemini VLM reconstruction node."""

import logging
import time
from pathlib import Path
from typing import Any

from src.agents.state import PageExtractionState
from src.core.logging import log_event
from src.domain.interfaces import VisionPageExtractor

logger = logging.getLogger(__name__)


def make_gemini_node(vlm_extractor: VisionPageExtractor | None) -> Any:  # noqa: ANN401
    """Build the ``gemini`` node bound to a concrete extractor.

    A failure here (e.g. an API error) is treated as a non-fatal, empty VLM
    result rather than aborting the whole page — Gemini is the last-resort,
    optional fallback step and `merge` will fall back to whatever native/OCR
    already produced.

    Args:
        vlm_extractor: The vision-language-model extractor to run, or None
            when no API key is configured. Routing only reaches this node
            when `gemini_available` was true in state, so a None extractor
            is never actually invoked as long as that flag is accurate.

    Returns:
        An async node function suitable for `StateGraph.add_node`.
    """

    async def gemini_node(state: PageExtractionState) -> dict:
        start = time.monotonic()
        try:
            result = await vlm_extractor.reconstruct_page(
                page_image_path=Path(state["page_image_path"]),
                page_number=state["page_number"],
                native_result=state.get("native_result"),
                ocr_result=state.get("ocr_result"),
            )
        except Exception as exc:  # noqa: BLE001
            log_event(
                logger,
                run_id=state["run_id"],
                page=state["page_number"],
                stage="gemini",
                provider="gemini",
                duration_ms=int((time.monotonic() - start) * 1000),
                status="error",
                error=str(exc),
            )
            return {"warnings": [*state.get("warnings", []), f"Gemini failed: {exc}"]}

        log_event(
            logger,
            run_id=state["run_id"],
            page=state["page_number"],
            stage="gemini",
            provider="gemini",
            duration_ms=int((time.monotonic() - start) * 1000),
            status="completed",
        )
        return {"vlm_result": result}

    return gemini_node
