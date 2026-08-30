"""Quality-assessment node for the native extraction result."""

import logging

from src.agents.state import PageExtractionState
from src.core.logging import log_event
from src.domain.quality import assess_quality

logger = logging.getLogger(__name__)


async def assess_native_node(state: PageExtractionState) -> dict:
    """Score the native result against the configured native-quality threshold.

    Args:
        state: Current graph state; requires `native_result` to be set.

    Returns:
        A partial state update setting `native_quality`.
    """
    assessment = assess_quality(state["native_result"], threshold=state["native_quality_threshold"])
    log_event(
        logger,
        run_id=state["run_id"],
        page=state["page_number"],
        stage="assess_native",
        score=round(assessment.score, 2),
        status=assessment.status,
        reasons=";".join(assessment.reasons) or "-",
    )
    return {"native_quality": assessment}
