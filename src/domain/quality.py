"""Deterministic page-quality assessment.

Decides whether a native (or OCR) extraction result is good enough to accept,
or whether the pipeline should fall back to the next provider. The threshold
is centralized here rather than scattered through the codebase.
"""

import re
import string

from pydantic import BaseModel

from src.domain.models import ProviderPageResult

_PRINTABLE = set(string.printable)
_MIN_TEXT_LENGTH = 20
_MIN_PRINTABLE_RATIO = 0.85
_REPEATED_CHAR_PATTERN = re.compile(r"(.)\1{9,}")


class PageQualityAssessment(BaseModel):
    """Result of running `assess_quality`."""

    score: float
    status: str
    reasons: list[str]


def assess_quality(result: ProviderPageResult, *, threshold: float) -> PageQualityAssessment:
    """Score a provider result and decide accept/fallback/failed.

    Args:
        result: The provider's normalized page result.
        threshold: Minimum score required to accept the result outright.

    Returns:
        A PageQualityAssessment with a score in [0, 1], a status, and reasons
        for any deduction.
    """
    reasons: list[str] = []
    text = result.text or ""

    if not text.strip():
        reasons.append("empty extraction")
        return PageQualityAssessment(score=0.0, status="fallback", reasons=reasons)

    score = 1.0

    if len(text.strip()) < _MIN_TEXT_LENGTH:
        score -= 0.4
        reasons.append("native text coverage too low")

    printable_ratio = sum(1 for ch in text if ch in _PRINTABLE) / len(text)
    if printable_ratio < _MIN_PRINTABLE_RATIO:
        score -= 0.3
        reasons.append("low printable-character ratio")

    if _REPEATED_CHAR_PATTERN.search(text):
        score -= 0.3
        reasons.append("corrupted repeated characters")

    if not result.blocks:
        score -= 0.2
        reasons.append("no blocks detected")

    for block in result.blocks:
        if block.type == "table" and block.table is not None:
            expected_cells = block.table.rows * block.table.columns
            actual_cells = sum(len(row) for row in block.table.cells)
            if expected_cells and actual_cells < expected_cells:
                score -= 0.15
                reasons.append("table cells incomplete")
                break

    score = max(0.0, min(1.0, score))
    status = "accepted" if score >= threshold else "fallback"
    return PageQualityAssessment(score=score, status=status, reasons=reasons)
