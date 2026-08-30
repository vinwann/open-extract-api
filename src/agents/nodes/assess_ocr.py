"""Quality-assessment node for the OCR extraction result."""

import logging

from src.agents.state import PageExtractionState
from src.core.logging import log_event
from src.domain.quality import assess_quality

logger = logging.getLogger(__name__)


async def assess_ocr_node(state: PageExtractionState) -> dict:
    """Score the OCR result against the configured OCR-quality threshold.

    Args:
        state: Current graph state; requires `ocr_result` to be set.

    Returns:
        A partial state update setting `ocr_quality`.
    """
    assessment = assess_quality(state["ocr_result"], threshold=state["ocr_quality_threshold"])
    log_event(
        logger,
        run_id=state["run_id"],
        page=state["page_number"],
        stage="assess_ocr",
        score=round(assessment.score, 2),
        status=assessment.status,
        reasons=";".join(assessment.reasons) or "-",
    )
    return {"ocr_quality": assessment}
