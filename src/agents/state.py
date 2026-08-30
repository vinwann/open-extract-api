"""LangGraph state for one page's extraction run.

One graph invocation processes exactly one page; running the same small
graph once per page is what gives the pipeline its "page 1 graph, page 2
graph, ..." structure. Only file paths are carried in state, never image bytes.
"""

from typing import TypedDict

from src.domain.models import ProviderPageResult
from src.domain.quality import PageQualityAssessment


class PageExtractionState(TypedDict):
    """Mutable state threaded through one page's LangGraph run."""

    run_id: str
    page_number: int

    pdf_path: str
    page_image_path: str
    rendered_width: int
    rendered_height: int

    enable_ocr_fallback: bool
    enable_gemini_fallback: bool
    gemini_available: bool
    native_quality_threshold: float
    ocr_quality_threshold: float

    native_result: ProviderPageResult | None
    native_quality: PageQualityAssessment | None

    ocr_result: ProviderPageResult | None
    ocr_quality: PageQualityAssessment | None

    vlm_result: ProviderPageResult | None

    final_result: ProviderPageResult | None
    final_quality: dict | None
    final_processing: dict | None

    agent_steps: list[dict[str, str]]
    warnings: list[str]
    errors: list[str]
