"""Native (Docling) extraction node."""

import logging
import time
from pathlib import Path
from typing import Any

from src.agents.state import PageExtractionState
from src.core.logging import log_event
from src.domain.interfaces import NativePageExtractor

logger = logging.getLogger(__name__)


def make_native_node(native_extractor: NativePageExtractor) -> Any:  # noqa: ANN401
    """Build the ``native_extract`` node bound to a concrete extractor.

    Args:
        native_extractor: The native page extractor to run (Docling).

    Returns:
        An async node function suitable for `StateGraph.add_node`.
    """

    async def native_node(state: PageExtractionState) -> dict:
        start = time.monotonic()
        result = await native_extractor.extract_page(
            pdf_path=Path(state["pdf_path"]),
            page_number=state["page_number"],
            page_image_path=Path(state["page_image_path"]),
        )
        log_event(
            logger,
            run_id=state["run_id"],
            page=state["page_number"],
            stage="native_extract",
            provider=result.provider,
            duration_ms=int((time.monotonic() - start) * 1000),
            status="completed",
        )
        return {"native_result": result}

    return native_node
