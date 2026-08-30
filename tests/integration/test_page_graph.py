"""End-to-end tests of the compiled LangGraph page-extraction state machine.

Uses fake provider extractors (not real Docling/RapidOCR/Gemini) so routing
behavior can be asserted deterministically and quickly: which nodes actually
ran, and what the graph decided the final result should be.
"""

from pathlib import Path

import pytest

from src.agents.graph import build_page_graph
from src.domain.models import AgentDecision, BlockProvenance, DocumentBlock, ProviderPageResult
from src.domain.quality import PageQualityAssessment


def _block(provider: str, text: str) -> DocumentBlock:
    return DocumentBlock(id="b0", type="paragraph", page_number=1, reading_order=0, text=text, provenance=BlockProvenance(provider=provider))


class FakeNative:
    def __init__(self, result: ProviderPageResult) -> None:
        self.result = result
        self.calls = 0

    async def extract_page(self, *, pdf_path: Path, page_number: int, page_image_path: Path) -> ProviderPageResult:  # noqa: ARG002
        self.calls += 1
        return self.result


class FakeOCR:
    def __init__(self, result: ProviderPageResult) -> None:
        self.result = result
        self.calls = 0

    async def extract_page(self, *, page_image_path: Path, page_number: int) -> ProviderPageResult:  # noqa: ARG002
        self.calls += 1
        return self.result


class FakeGemini:
    def __init__(self, result: ProviderPageResult, decisions: list[AgentDecision] | None = None) -> None:
        self.result = result
        self.decisions = decisions or []
        self.decision_calls = 0
        self.calls = 0

    async def assess_native_page(self, *, page_image_path, page_number, native_result, threshold) -> PageQualityAssessment:  # noqa: ANN001, ARG002
        return PageQualityAssessment(score=1.0, status="accepted", reasons=[])

    async def choose_next_tool(self, *, page_image_path, page_number, native_result, ocr_result, available_tools) -> AgentDecision:  # noqa: ANN001, ARG002
        self.decision_calls += 1
        if self.decisions:
            return self.decisions.pop(0)
        return AgentDecision(tool_name=available_tools[0], score=0.0, reasons=["test default decision"])

    async def reconstruct_page(self, *, page_image_path, page_number, native_result, ocr_result) -> ProviderPageResult:  # noqa: ANN001, ARG002
        self.calls += 1
        return self.result


def _base_state(**overrides) -> dict:
    state = {
        "run_id": "run_test",
        "page_number": 1,
        "pdf_path": "input.pdf",
        "page_image_path": "page.png",
        "rendered_width": 1000,
        "rendered_height": 1000,
        "enable_ocr_fallback": True,
        "enable_gemini_fallback": True,
        "gemini_available": True,
        "native_quality_threshold": 0.85,
        "ocr_quality_threshold": 0.80,
        "native_result": None,
        "native_quality": None,
        "ocr_result": None,
        "ocr_quality": None,
        "vlm_result": None,
        "final_result": None,
        "final_quality": None,
        "final_processing": None,
        "agent_steps": [],
        "warnings": [],
        "errors": [],
    }
    state.update(overrides)
    return state


@pytest.mark.asyncio
async def test_good_native_result_skips_ocr_and_gemini() -> None:
    native = FakeNative(
        ProviderPageResult(
            provider="docling", blocks=[_block("docling", "plenty of good quality native text here")], text="plenty of good quality native text here"
        )
    )
    ocr = FakeOCR(ProviderPageResult(provider="unlimited_ocr", blocks=[], text=""))
    gemini = FakeGemini(
        ProviderPageResult(provider="gemini", blocks=[], text=""),
        decisions=[
            AgentDecision(tool_name="docling_extract_page", score=0.0, reasons=["run Docling first"]),
            AgentDecision(tool_name="accept_docling_result", content_makes_sense=True, score=1.0, reasons=["Docling matches image"]),
        ],
    )
    graph = build_page_graph(native, ocr, gemini)

    result = await graph.ainvoke(_base_state())

    assert native.calls == 1
    assert gemini.decision_calls == 2
    assert ocr.calls == 0
    assert gemini.calls == 0
    assert result["final_quality"]["status"] == "accepted"
    assert result["final_result"].provider == "docling"


@pytest.mark.asyncio
async def test_poor_native_falls_back_to_ocr_then_gemini_reconstructs_from_both_outputs() -> None:
    native = FakeNative(ProviderPageResult(provider="docling", blocks=[], text=""))
    ocr = FakeOCR(
        ProviderPageResult(
            provider="unlimited_ocr",
            blocks=[_block("unlimited_ocr", "ocr recovered plenty of good readable text")],
            text="ocr recovered plenty of good readable text",
        )
    )
    gemini = FakeGemini(
        ProviderPageResult(
            provider="gemini",
            blocks=[_block("gemini", "agent reconstructed from both outputs")],
            text="agent reconstructed from both outputs",
        ),
        decisions=[
            AgentDecision(tool_name="docling_extract_page", score=0.0, reasons=["run Docling first"]),
            AgentDecision(tool_name="unlimited_ocr_extract_page", score=0.2, reasons=["Docling text does not match image"]),
            AgentDecision(tool_name="reconstruct_page", score=0.9, reasons=["use both tool outputs"]),
        ],
    )
    graph = build_page_graph(native, ocr, gemini)

    result = await graph.ainvoke(_base_state())

    assert native.calls == 1
    assert gemini.decision_calls == 3
    assert ocr.calls == 1
    assert gemini.calls == 1
    assert result["final_quality"]["status"] == "accepted"
    assert result["final_result"].provider == "gemini"
    assert result["final_result"].text == "agent reconstructed from both outputs"


@pytest.mark.asyncio
async def test_poor_native_and_ocr_falls_back_to_gemini() -> None:
    native = FakeNative(ProviderPageResult(provider="docling", blocks=[], text=""))
    ocr = FakeOCR(ProviderPageResult(provider="unlimited_ocr", blocks=[], text=""))
    gemini = FakeGemini(
        ProviderPageResult(provider="gemini", blocks=[_block("gemini", "gemini reconstructed text")], text="gemini reconstructed text"),
        decisions=[
            AgentDecision(tool_name="docling_extract_page", score=0.0, reasons=["run Docling first"]),
            AgentDecision(tool_name="unlimited_ocr_extract_page", score=0.1, reasons=["Docling extraction is empty"]),
            AgentDecision(tool_name="reconstruct_page", score=0.9, reasons=["OCR is weak; reconstruct from image"]),
        ],
    )
    graph = build_page_graph(native, ocr, gemini)

    result = await graph.ainvoke(_base_state())

    assert native.calls == 1
    assert gemini.decision_calls == 3
    assert ocr.calls == 1
    assert gemini.calls == 1
    assert result["final_quality"]["status"] == "accepted"
    assert result["final_result"].provider == "gemini"


@pytest.mark.asyncio
async def test_disabled_fallbacks_report_failed_without_calling_ocr_or_gemini() -> None:
    native = FakeNative(ProviderPageResult(provider="docling", blocks=[], text=""))
    ocr = FakeOCR(ProviderPageResult(provider="unlimited_ocr", blocks=[], text="should not be called"))
    gemini = FakeGemini(ProviderPageResult(provider="gemini", blocks=[], text="should not be called"))
    graph = build_page_graph(native, ocr, gemini)

    result = await graph.ainvoke(_base_state(enable_ocr_fallback=False, enable_gemini_fallback=False))

    assert ocr.calls == 0
    assert gemini.calls == 0
    assert result["final_quality"]["status"] == "failed"


@pytest.mark.asyncio
async def test_gemini_unavailable_uses_accepted_ocr_result() -> None:
    native = FakeNative(ProviderPageResult(provider="docling", blocks=[], text=""))
    ocr = FakeOCR(
        ProviderPageResult(
            provider="unlimited_ocr",
            blocks=[_block("unlimited_ocr", "ocr recovered plenty of good readable text")],
            text="ocr recovered plenty of good readable text",
        )
    )
    gemini = FakeGemini(ProviderPageResult(provider="gemini", blocks=[], text="should not be called"))
    graph = build_page_graph(native, ocr, gemini)

    result = await graph.ainvoke(_base_state(gemini_available=False))

    assert native.calls == 1
    assert gemini.decision_calls == 0
    assert ocr.calls == 1
    assert gemini.calls == 0
    assert result["final_quality"]["status"] == "accepted"
    assert result["final_result"].text == "ocr recovered plenty of good readable text"


@pytest.mark.asyncio
async def test_gemini_unavailable_stops_at_ocr_fallback_result() -> None:
    native = FakeNative(ProviderPageResult(provider="docling", blocks=[], text=""))
    # Non-empty but low-quality OCR text (corrupted repeated characters) so this is a genuine
    # "did its best, still marginal" fallback rather than the "nothing at all" failed case.
    low_quality_text = "a" * 30
    ocr = FakeOCR(ProviderPageResult(provider="unlimited_ocr", blocks=[_block("unlimited_ocr", low_quality_text)], text=low_quality_text))
    gemini = FakeGemini(ProviderPageResult(provider="gemini", blocks=[], text="should not be called"))
    graph = build_page_graph(native, ocr, gemini)

    result = await graph.ainvoke(_base_state(gemini_available=False))

    assert ocr.calls == 1
    assert gemini.calls == 0
    assert result["final_quality"]["status"] == "fallback"
