"""OCR (Unlimited OCR / RapidOCR) extraction node."""

import logging
import time
from pathlib import Path
from typing import Any

from src.agents.state import PageExtractionState
from src.core.logging import log_event
from src.domain.interfaces import OCRPageExtractor
from src.domain.models import ProviderPageResult

logger = logging.getLogger(__name__)


def make_ocr_node(ocr_extractor: OCRPageExtractor) -> Any:  # noqa: ANN401
    """Build the ``ocr`` node bound to a concrete extractor.

    A failure here is treated as a non-fatal, empty OCR result (so quality
    assessment naturally routes onward to Gemini or merge) rather than
    aborting the whole page — OCR is an optional fallback step.

    Args:
        ocr_extractor: The OCR page extractor to run (RapidOCR).

    Returns:
        An async node function suitable for `StateGraph.add_node`.
    """

    async def ocr_node(state: PageExtractionState) -> dict:
        start = time.monotonic()
        status = "completed"
        try:
            result = await ocr_extractor.extract_page(page_image_path=Path(state["page_image_path"]), page_number=state["page_number"])
        except Exception as exc:  # noqa: BLE001
            result = ProviderPageResult(provider="unlimited_ocr", blocks=[], text="", warnings=[f"OCR failed: {exc}"])
            status = "error"
        log_event(
            logger,
            run_id=state["run_id"],
            page=state["page_number"],
            stage="ocr",
            provider="unlimited_ocr",
            duration_ms=int((time.monotonic() - start) * 1000),
            status=status,
        )
        return {"ocr_result": result}

    return ocr_node
