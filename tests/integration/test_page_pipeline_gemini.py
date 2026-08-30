"""End-to-end test of the Gemini fallback path through the real `PagePipeline`.

No real Gemini API key is used or required — per spec, Gemini must be
mockable in tests. A stub `VisionPageExtractor` stands in for the real
`GeminiPageExtractor`, while native/OCR extraction are also stubbed as
empty/poor so routing genuinely reaches the "gemini" node. Rendering,
graph execution, merging, annotation, and artifact persistence are all real.
"""

from pathlib import Path

from src.agents.graph import build_page_graph
from src.application.page_pipeline import PagePipeline
from src.core.config import Settings
from src.domain.models import BlockProvenance, DocumentBlock, ParseOptions, ProviderPageResult
from src.infrastructure.storage.local_runs import RunStorage


class EmptyNative:
    async def extract_page(self, *, pdf_path: Path, page_number: int, page_image_path: Path) -> ProviderPageResult:  # noqa: ARG002
        return ProviderPageResult(provider="docling", blocks=[], text="")


class EmptyOCR:
    async def extract_page(self, *, page_image_path: Path, page_number: int) -> ProviderPageResult:  # noqa: ARG002
        return ProviderPageResult(provider="unlimited_ocr", blocks=[], text="")


class StubGemini:
    async def reconstruct_page(self, *, page_image_path, page_number, native_result, ocr_result) -> ProviderPageResult:  # noqa: ANN001, ARG002
        block = DocumentBlock(
            id="gemini_b0",
            type="heading",
            page_number=page_number,
            reading_order=0,
            text="Reconstructed by Gemini",
            provenance=BlockProvenance(provider="gemini"),
        )
        return ProviderPageResult(provider="gemini", blocks=[block], text="Reconstructed by Gemini")


async def test_page_pipeline_uses_gemini_when_native_and_ocr_both_fail(tmp_path: Path, simple_text_pdf_bytes: bytes) -> None:
    pdf_path = tmp_path / "input.pdf"
    pdf_path.write_bytes(simple_text_pdf_bytes)

    settings = Settings(run_data_dir=tmp_path / "runs")
    storage = RunStorage(settings.run_data_dir, "run_gemini_test")
    storage.create()

    graph = build_page_graph(EmptyNative(), EmptyOCR(), StubGemini())
    pipeline = PagePipeline(graph, settings, gemini_available=True)

    options = ParseOptions(enable_ocr_fallback=True, enable_gemini_fallback=True, draw_bounding_boxes=True)
    page = await pipeline.process(storage, pdf_path, 1, options=options)

    assert page.processing.vlm_used is True
    assert page.processing.native_used is True  # native always runs first, even though its result was empty
    assert page.processing.ocr_used is True
    assert page.text == "Reconstructed by Gemini"
    assert page.markdown == "# Reconstructed by Gemini"
    assert page.quality.status == "accepted"
    assert storage.page_json(1).is_file()
    assert storage.annotated_png(1).is_file()
