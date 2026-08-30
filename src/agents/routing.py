"""Conditional edge functions deciding where a page's graph run goes next."""

from src.agents.state import PageExtractionState

ROUTE_MERGE = "merge"
ROUTE_OCR = "ocr"
ROUTE_GEMINI = "gemini"


def route_after_native(state: PageExtractionState) -> str:
    """Decide the next node after the native result has been assessed.

    Args:
        state: Current graph state; requires `native_quality` to be set.

    Returns:
        "merge" if native was accepted, else "ocr" or "gemini" if enabled
        and available, else "merge" as a last resort.
    """
    if state["native_quality"].status == "accepted":
        return ROUTE_MERGE
    if state["enable_ocr_fallback"]:
        return ROUTE_OCR
    if state["enable_gemini_fallback"] and state["gemini_available"]:
        return ROUTE_GEMINI
    return ROUTE_MERGE


def route_after_ocr(state: PageExtractionState) -> str:
    """Decide the next node after the OCR result has been assessed.

    Args:
        state: Current graph state; requires `ocr_quality` to be set.

    Returns:
        "gemini" when the reconstruction agent is available, else "merge".
        OCR is treated as evidence for reconstruction rather than the final
        answer whenever Gemini can run.
    """
    if state["enable_gemini_fallback"] and state["gemini_available"]:
        return ROUTE_GEMINI
    return ROUTE_MERGE
