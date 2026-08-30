"""Tests for the LangGraph conditional routing functions."""

from src.agents.routing import route_after_native, route_after_ocr
from src.domain.quality import PageQualityAssessment


def _state(**overrides) -> dict:
    base = {
        "enable_ocr_fallback": True,
        "enable_gemini_fallback": True,
        "gemini_available": True,
    }
    base.update(overrides)
    return base


def test_route_after_native_accepts_when_quality_good() -> None:
    state = _state(native_quality=PageQualityAssessment(score=1.0, status="accepted", reasons=[]))
    assert route_after_native(state) == "merge"


def test_route_after_native_falls_back_to_ocr_when_enabled() -> None:
    state = _state(native_quality=PageQualityAssessment(score=0.0, status="fallback", reasons=["empty"]))
    assert route_after_native(state) == "ocr"


def test_route_after_native_skips_ocr_when_disabled_and_goes_to_gemini() -> None:
    state = _state(native_quality=PageQualityAssessment(score=0.0, status="fallback", reasons=["empty"]), enable_ocr_fallback=False)
    assert route_after_native(state) == "gemini"


def test_route_after_native_goes_to_merge_when_no_fallback_available() -> None:
    state = _state(
        native_quality=PageQualityAssessment(score=0.0, status="fallback", reasons=["empty"]),
        enable_ocr_fallback=False,
        enable_gemini_fallback=False,
    )
    assert route_after_native(state) == "merge"


def test_route_after_native_skips_gemini_when_unavailable() -> None:
    state = _state(
        native_quality=PageQualityAssessment(score=0.0, status="fallback", reasons=["empty"]),
        enable_ocr_fallback=False,
        gemini_available=False,
    )
    assert route_after_native(state) == "merge"


def test_route_after_ocr_reconstructs_with_gemini_when_available() -> None:
    state = _state(ocr_quality=PageQualityAssessment(score=0.9, status="accepted", reasons=[]))
    assert route_after_ocr(state) == "gemini"


def test_route_after_ocr_falls_back_to_gemini_when_enabled_and_available() -> None:
    state = _state(ocr_quality=PageQualityAssessment(score=0.1, status="fallback", reasons=["low quality"]))
    assert route_after_ocr(state) == "gemini"


def test_route_after_ocr_goes_to_merge_when_gemini_unavailable() -> None:
    state = _state(ocr_quality=PageQualityAssessment(score=0.1, status="fallback", reasons=["low quality"]), gemini_available=False)
    assert route_after_ocr(state) == "merge"
