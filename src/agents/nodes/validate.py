"""Validation node: deterministic structural checks on the merged blocks."""

import logging

from src.agents.state import PageExtractionState
from src.core.logging import log_event
from src.domain.validation import validate_blocks

logger = logging.getLogger(__name__)


async def validate_node(state: PageExtractionState) -> dict:
    """Run deterministic validation over the final merged blocks.

    Args:
        state: Current graph state; requires `final_result` to be set.

    Returns:
        A partial state update appending any validation warnings.
    """
    new_warnings = validate_blocks(state["final_result"].blocks)
    log_event(
        logger,
        run_id=state["run_id"],
        page=state["page_number"],
        stage="validate",
        warning_count=len(new_warnings),
        status="completed",
    )
    return {"warnings": [*state.get("warnings", []), *new_warnings]}
