"""Tests for the conservative Docling/OCR merge strategy and final rollup."""

from src.application.merge import merge_native_and_ocr, merge_page_results
from src.domain.models import BlockProvenance, BoundingBox, DocumentBlock, ProviderPageResult
from src.domain.quality import PageQualityAssessment

_PROV = BlockProvenance(provider="docling")
_BBOX = BoundingBox.from_pixels(0, 0, 10, 10, 100, 100)


def _text_block(provider: str = "docling") -> DocumentBlock:
    return DocumentBlock(
        id="b0", type="paragraph", page_number=1, reading_order=0, bbox=_BBOX, text="native text", provenance=BlockProvenance(provider=provider)
    )


def test_merge_native_and_ocr_uses_ocr_wholesale_when_native_has_no_structure() -> None:
    native = ProviderPageResult(provider="docling", blocks=[], text="")
    ocr = ProviderPageResult(provider="unlimited_ocr", blocks=[_text_block("unlimited_ocr")], text="ocr text")

    merged = merge_native_and_ocr(native, ocr)

    assert merged.provider == "merged"
    assert merged.text == "ocr text"
    assert merged.blocks == ocr.blocks


def test_merge_native_and_ocr_keeps_native_geometry_but_prefers_ocr_text() -> None:
    native = ProviderPageResult(provider="docling", blocks=[_text_block("docling")], text="poor native text")
    ocr = ProviderPageResult(provider="unlimited_ocr", blocks=[], text="much better ocr text")

    merged = merge_native_and_ocr(native, ocr)

    assert merged.text == "much better ocr text"
    assert merged.blocks[0].bbox == _BBOX
    assert merged.blocks[0].provenance.provider == "merged"
    assert merged.blocks[0].provenance.sources == ["docling", "unlimited_ocr"]
    # Block-level text is intentionally left untouched (no per-block OCR alignment in the MVP).
    assert merged.blocks[0].text == "native text"


def test_merge_page_results_accepts_native_when_quality_is_good() -> None:
    native = ProviderPageResult(provider="docling", blocks=[_text_block()], text="good text")
    native_quality = PageQualityAssessment(score=1.0, status="accepted", reasons=[])

    outcome = merge_page_results(native_result=native, native_quality=native_quality, ocr_result=None, ocr_quality=None, vlm_result=None)

    assert outcome.quality.status == "accepted"
    assert outcome.quality.reasons == []
    assert outcome.processing.native_used is True
    assert outcome.processing.ocr_used is False
    assert outcome.result is native


def test_merge_page_results_falls_through_to_ocr_when_native_poor() -> None:
    native = ProviderPageResult(provider="docling", blocks=[], text="")
    native_quality = PageQualityAssessment(score=0.0, status="fallback", reasons=["empty extraction"])
    ocr = ProviderPageResult(provider="unlimited_ocr", blocks=[_text_block("unlimited_ocr")], text="ocr text")
    ocr_quality = PageQualityAssessment(score=0.95, status="accepted", reasons=[])

    outcome = merge_page_results(native_result=native, native_quality=native_quality, ocr_result=ocr, ocr_quality=ocr_quality, vlm_result=None)

    assert outcome.quality.status == "accepted"
    assert outcome.quality.reasons == ["empty extraction"]
    assert outcome.processing.ocr_used is True
    assert outcome.processing.vlm_used is False


def test_merge_page_results_uses_gemini_when_provided() -> None:
    native_quality = PageQualityAssessment(score=0.0, status="fallback", reasons=["empty extraction"])
    ocr_quality = PageQualityAssessment(score=0.2, status="fallback", reasons=["low printable-character ratio"])
    vlm_result = ProviderPageResult(provider="gemini", blocks=[_text_block("gemini")], text="gemini text")

    outcome = merge_page_results(native_result=None, native_quality=native_quality, ocr_result=None, ocr_quality=ocr_quality, vlm_result=vlm_result)

    assert outcome.result is vlm_result
    assert outcome.quality.status == "accepted"
    assert "empty extraction" in outcome.quality.reasons
    assert "low printable-character ratio" in outcome.quality.reasons
    assert outcome.processing.vlm_used is True


def test_merge_page_results_reports_failed_when_nothing_usable() -> None:
    native_quality = PageQualityAssessment(score=0.0, status="fallback", reasons=["empty extraction"])

    outcome = merge_page_results(native_result=None, native_quality=native_quality, ocr_result=None, ocr_quality=None, vlm_result=None)

    assert outcome.quality.status == "failed"
    assert outcome.result.blocks == []
