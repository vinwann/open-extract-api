"""Conservative Docling/OCR merge strategy plus final quality/provenance rollup.

This is the single place that decides, given whatever combination of
native/OCR/Gemini results a page's LangGraph run produced, what the final
`ProviderPageResult` and reported `PageQuality` should be. See
`merge_native_and_ocr` for the merge rule itself (spec: never blindly discard
Docling geometry, prefer OCR text when native quality was poor).
"""

from pydantic import BaseModel

from src.domain.models import BlockProvenance, PageQuality, ProcessingInfo, ProviderPageResult
from src.domain.quality import PageQualityAssessment


class MergeOutcome(BaseModel):
    """The final result, quality, and processing summary for a page."""

    result: ProviderPageResult
    quality: PageQuality
    processing: ProcessingInfo


def merge_native_and_ocr(native: ProviderPageResult, ocr: ProviderPageResult) -> ProviderPageResult:
    """Conservatively merge a low-quality native result with an accepted OCR result.

    If native produced no structure at all, OCR's blocks and text are used
    wholesale. Otherwise native's layout/table geometry is kept (it is
    usually still spatially correct even when its text quality is poor), and
    OCR's text is used for the page's plain-text output. Block-level text is
    intentionally not blended (no reliable per-block OCR-to-bbox alignment in
    this MVP), so native block text is left untouched.

    Args:
        native: The native (Docling) extraction result.
        ocr: The accepted OCR extraction result.

    Returns:
        The merged provider result, with provider set to "merged".
    """
    if not native.blocks:
        return ProviderPageResult(
            provider="merged",
            blocks=ocr.blocks,
            text=ocr.text,
            warnings=[*ocr.warnings, "native produced no structure; used OCR blocks and text"],
        )

    merged_blocks = [
        block.model_copy(update={"provenance": BlockProvenance(provider="merged", sources=[native.provider, ocr.provider])})
        for block in native.blocks
    ]
    return ProviderPageResult(
        provider="merged",
        blocks=merged_blocks,
        text=ocr.text,
        warnings=[*native.warnings, *ocr.warnings, "kept native layout/table geometry; used OCR text for the plain-text output"],
    )


def merge_page_results(
    *,
    native_result: ProviderPageResult | None,
    native_quality: PageQualityAssessment | None,
    ocr_result: ProviderPageResult | None,
    ocr_quality: PageQualityAssessment | None,
    vlm_result: ProviderPageResult | None,
) -> MergeOutcome:
    """Decide the final result for a page from whatever the graph run produced.

    Args:
        native_result: Docling's result, if the native node ran.
        native_quality: The quality assessment of `native_result`, if assessed.
        ocr_result: RapidOCR's result, if the OCR node ran.
        ocr_quality: The quality assessment of `ocr_result`, if assessed.
        vlm_result: Gemini's structured reconstruction, if the Gemini node ran.

    Returns:
        The final provider result plus a PageQuality and ProcessingInfo summary.
    """
    fallback_reasons = list(native_quality.reasons) if native_quality else []

    if native_quality is not None and native_quality.status == "accepted":
        return MergeOutcome(
            result=native_result,
            quality=PageQuality(score=native_quality.score, status="accepted", reasons=[]),
            processing=ProcessingInfo(native_parser=native_result.provider, native_used=True, ocr_used=False, vlm_used=False),
        )

    if vlm_result is not None:
        fallback_reasons += ocr_quality.reasons if ocr_quality else []
        return MergeOutcome(
            result=vlm_result,
            quality=PageQuality(score=1.0, status="accepted", reasons=fallback_reasons),
            processing=ProcessingInfo(
                native_parser=native_result.provider if native_result else None,
                native_used=native_result is not None,
                ocr_used=ocr_result is not None,
                vlm_used=True,
            ),
        )

    if ocr_quality is not None and ocr_quality.status == "accepted":
        merged_result = merge_native_and_ocr(native_result, ocr_result) if native_result is not None else ocr_result
        return MergeOutcome(
            result=merged_result,
            quality=PageQuality(score=ocr_quality.score, status="accepted", reasons=fallback_reasons),
            processing=ProcessingInfo(
                native_parser=native_result.provider if native_result else None,
                native_used=native_result is not None,
                ocr_used=True,
                vlm_used=False,
            ),
        )

    best_effort = ocr_result or native_result or ProviderPageResult(provider="none", blocks=[], text="")
    fallback_reasons += ocr_quality.reasons if ocr_quality else []
    status = "failed" if not best_effort.text.strip() and not best_effort.blocks else "fallback"
    score = max(native_quality.score if native_quality else 0.0, ocr_quality.score if ocr_quality else 0.0)
    return MergeOutcome(
        result=best_effort,
        quality=PageQuality(score=score, status=status, reasons=fallback_reasons),
        processing=ProcessingInfo(
            native_parser=native_result.provider if native_result else None,
            native_used=native_result is not None,
            ocr_used=ocr_result is not None,
            vlm_used=False,
        ),
    )
