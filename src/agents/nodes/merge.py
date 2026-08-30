"""Merge node: rolls up whichever provider results the graph run produced."""

import logging

from src.agents.state import PageExtractionState
from src.application.merge import merge_page_results
from src.core.logging import log_event

logger = logging.getLogger(__name__)


async def merge_node(state: PageExtractionState) -> dict:
    """Decide the final result/quality/processing summary for this page.

    Args:
        state: Current graph state, with whichever of native/OCR/Gemini ran.

    Returns:
        A partial state update setting `final_result`, `final_quality`, and
        `final_processing`.
    """
    outcome = merge_page_results(
        native_result=state.get("native_result"),
        native_quality=state.get("native_quality"),
        ocr_result=state.get("ocr_result"),
        ocr_quality=state.get("ocr_quality"),
        vlm_result=state.get("vlm_result"),
    )
    log_event(
        logger,
        run_id=state["run_id"],
        page=state["page_number"],
        stage="merge",
        provider=outcome.result.provider,
        status=outcome.quality.status,
        score=round(outcome.quality.score, 2),
    )
    return {
        "final_result": outcome.result,
        "final_quality": outcome.quality.model_dump(),
        "final_processing": outcome.processing.model_dump(),
    }
