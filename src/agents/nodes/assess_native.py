"""Quality-assessment node for the native extraction result."""

import logging
from pathlib import Path
from typing import Any

from src.agents.state import PageExtractionState
from src.core.logging import log_event
from src.domain.interfaces import VisionPageExtractor
from src.domain.quality import assess_quality

logger = logging.getLogger(__name__)


def make_assess_native_node(vlm_extractor: VisionPageExtractor | None) -> Any:  # noqa: ANN401
    """Build the ``assess_native`` node.

    Args:
        vlm_extractor: Gemini-backed extractor used to judge Docling output
            against the page image when available.

    Returns:
        An async node function suitable for `StateGraph.add_node`.
    """

    async def assess_native_node(state: PageExtractionState) -> dict:
        """Score the native result against the configured native-quality threshold.

        Args:
            state: Current graph state; requires `native_result` to be set.

        Returns:
            A partial state update setting `native_quality`.
        """
        stage = "assess_native"
        warnings = state.get("warnings", [])
        if state["enable_gemini_fallback"] and state["gemini_available"] and vlm_extractor is not None:
            try:
                assessment = await vlm_extractor.assess_native_page(
                    page_image_path=Path(state["page_image_path"]),
                    page_number=state["page_number"],
                    native_result=state["native_result"],
                    threshold=state["native_quality_threshold"],
                )
                stage = "assess_native_agent"
            except Exception as exc:  # noqa: BLE001
                warnings = [*warnings, f"Gemini native-quality assessment failed: {exc}"]
                assessment = assess_quality(state["native_result"], threshold=state["native_quality_threshold"])
        else:
            assessment = assess_quality(state["native_result"], threshold=state["native_quality_threshold"])

        log_event(
            logger,
            run_id=state["run_id"],
            page=state["page_number"],
            stage=stage,
            score=round(assessment.score, 2),
            status=assessment.status,
            reasons=";".join(assessment.reasons) or "-",
        )
        return {"native_quality": assessment, "warnings": warnings}

    return assess_native_node
