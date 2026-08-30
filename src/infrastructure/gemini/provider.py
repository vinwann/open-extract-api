"""Gemini VLM document extraction agent.

Gemini judges whether Docling's extraction makes sense against the rendered
page image. When Docling is rejected and OCR runs, Gemini receives the page
image plus Docling/OCR tool outputs and returns structured blocks. It is
never asked to produce final Markdown directly; that stays the job of the
central Markdown renderer.
"""

import asyncio
from pathlib import Path

from google import genai
from google.genai import types
from PIL import Image

from src.domain.models import AgentDecision, ProviderPageResult
from src.domain.quality import PageQualityAssessment
from src.infrastructure.gemini.mapper import map_gemini_reconstruction
from src.infrastructure.gemini.schema import GeminiPageReconstruction, GeminiQualityVerdict

_DEFAULT_MODEL = "gemini-2.5-flash"
_MAX_TOOL_TEXT_CHARS = 12000
_MAX_BLOCK_TEXT_CHARS = 500
_MAX_BLOCKS_IN_PROMPT = 80

_ORCHESTRATOR_PROMPT_TEMPLATE = """You are an agentic document extraction orchestrator for one PDF page.

You can choose exactly one next tool/action:
- docling_extract_page: run Docling to extract native PDF text, layout, tables, and blocks
- unlimited_ocr_extract_page: run Unlimited OCR on the rendered page image
- accept_docling_result: finish with Docling's output when it matches the page image
- reconstruct_page: use the page image plus Docling and Unlimited OCR outputs to reconstruct the page exactly
- finish_best_effort: finish without another model call only when no better tool is available

Required policy:
1. Always call docling_extract_page first if Docling has not run yet.
2. After Docling runs, compare its output with the page image.
   If the visible content, reading order, and important structure make sense, choose accept_docling_result.
3. If Docling does not make sense, choose unlimited_ocr_extract_page when OCR has not run and the OCR tool is available.
4. After OCR runs, choose reconstruct_page so the final extraction uses the image, Docling output, and OCR output together.
5. Do not invent visible text. The page image is the source of truth.

Available tools/actions:
{available_tools}

Current tool outputs:

--- Docling extraction ---
{native_output}

--- Unlimited OCR extraction ---
{ocr_output}
"""

_QUALITY_PROMPT_TEMPLATE = """You are the quality-checking step in an agentic document extraction workflow.

Your job is to decide whether the Docling extraction below accurately represents the visible page image.
Compare the extracted text and structure against the image.
Accept it only when the visible content, reading order, and important table/form structure make sense.

Return:
- content_makes_sense: true only if Docling can be used as the final page extraction
- score: 0.0 to 1.0 confidence in Docling's extraction quality
- reasons: concise reasons for accepting or rejecting the extraction

Docling extraction:
{native_output}
"""

_RECONSTRUCTION_PROMPT_TEMPLATE = """You are an agentic document extraction agent reconstructing one scanned/rendered document page image.

You have already used two extraction tools:
- Docling: best at native PDF structure, layout, tables, and reading order
- Unlimited OCR: best at recovering visible text from the rendered page image

Use the page image as the source of truth. Use Docling and Unlimited OCR as evidence, but verify both against the image.
Reconstruct the page as it is, without summarizing, correcting, inventing, or omitting visible content.

Return a list of content blocks covering the entire page, in natural reading order. For each block, set:
- type: one of heading, paragraph, list, table, figure, key_value
- text: the exact visible text for non-table blocks (omit for tables/figures with no caption)
- level: heading level (1-6), only for headings
- items: list item strings, only for list blocks
- table_rows / table_columns / table_cells: only for table blocks; table_cells is a 2D grid, one entry per HTML row, \
preserving row/column order and blank cells exactly as shown — never invent a value that is not visible
- nx0/ny0/nx1/ny1: the block's bounding box as a fraction (0.0-1.0) of the page width/height, top-left origin, \
if you can estimate it; omit if unsure

Tool outputs are provided below for context only:

--- Docling extraction ---
{native_output}

--- Unlimited OCR extraction ---
{ocr_output}
"""


def _build_quality_prompt(native_result: ProviderPageResult) -> str:
    return _QUALITY_PROMPT_TEMPLATE.format(native_output=_format_tool_output(native_result))


def _build_reconstruction_prompt(native_result: ProviderPageResult | None, ocr_result: ProviderPageResult | None) -> str:
    return _RECONSTRUCTION_PROMPT_TEMPLATE.format(
        native_output=_format_tool_output(native_result),
        ocr_output=_format_tool_output(ocr_result),
    )


def _format_tool_output(result: ProviderPageResult | None) -> str:
    if result is None:
        return "(none)"

    lines = [
        f"provider: {result.provider}",
        "plain_text:",
        _truncate(result.text.strip() or "(empty extraction)", _MAX_TOOL_TEXT_CHARS),
        "blocks:",
    ]
    if not result.blocks:
        lines.append("- (none)")
        return "\n".join(lines)

    for block in result.blocks[:_MAX_BLOCKS_IN_PROMPT]:
        bbox = ""
        if block.bbox is not None:
            bbox = f" bbox=({block.bbox.nx0:.3f},{block.bbox.ny0:.3f},{block.bbox.nx1:.3f},{block.bbox.ny1:.3f})"
        lines.append(f"- order={block.reading_order} type={block.type}{bbox} text={_truncate(_block_text(block), _MAX_BLOCK_TEXT_CHARS)}")
    if len(result.blocks) > _MAX_BLOCKS_IN_PROMPT:
        lines.append(f"- ({len(result.blocks) - _MAX_BLOCKS_IN_PROMPT} more blocks omitted)")
    return "\n".join(lines)


def _block_text(block: object) -> str:
    text = getattr(block, "text", None)
    if text:
        return str(text).replace("\n", " ")

    items = getattr(block, "items", None)
    if items:
        return " | ".join(str(item) for item in items)

    table = getattr(block, "table", None)
    if table is not None:
        cells = [" | ".join(cell.text for cell in row) for row in table.cells[:5]]
        return " / ".join(cells) or "(table)"

    return "(no text)"


def _truncate(value: str, max_chars: int) -> str:
    if len(value) <= max_chars:
        return value
    return f"{value[:max_chars]}... [truncated]"


class GeminiPageExtractor:
    """VLM-backed quality judge and page reconstructor."""

    def __init__(self, api_key: str, model: str) -> None:
        """Initialize the extractor with API credentials.

        Args:
            api_key: Gemini API key. Callers must not construct this class
                when the key is empty; the caller is responsible for gating
                on `Settings.gemini_fallback_available`.
            model: Gemini model name to use; falls back to a sane default
                when empty.
        """
        self._client = genai.Client(api_key=api_key)
        self._model = model or _DEFAULT_MODEL

    async def choose_next_tool(
        self,
        *,
        page_image_path: Path,
        page_number: int,  # noqa: ARG002
        native_result: ProviderPageResult | None,
        ocr_result: ProviderPageResult | None,
        available_tools: list[str],
    ) -> AgentDecision:
        """Choose the next extraction tool/action for the agent loop.

        Args:
            page_image_path: Path to the rendered page PNG.
            page_number: One-based page number.
            native_result: Docling tool output, if already run.
            ocr_result: OCR tool output, if already run.
            available_tools: Tool/action names the orchestrator may choose.

        Returns:
            A structured next-step decision.
        """
        image_bytes = page_image_path.read_bytes()
        prompt = _ORCHESTRATOR_PROMPT_TEMPLATE.format(
            available_tools="\n".join(f"- {tool}" for tool in available_tools),
            native_output=_format_tool_output(native_result),
            ocr_output=_format_tool_output(ocr_result),
        )
        response = await asyncio.to_thread(self._generate_agent_decision, image_bytes, prompt)
        return response.parsed or AgentDecision(
            tool_name="finish_best_effort",
            content_makes_sense=False,
            score=0.0,
            reasons=["empty Gemini agent decision"],
        )

    async def assess_native_page(
        self,
        *,
        page_image_path: Path,
        page_number: int,  # noqa: ARG002
        native_result: ProviderPageResult,
        threshold: float,
    ) -> PageQualityAssessment:
        """Use Gemini to decide whether Docling's page extraction makes sense.

        Args:
            page_image_path: Path to the rendered page PNG.
            page_number: One-based page number.
            native_result: Docling's extraction result.
            threshold: Minimum Gemini quality score required for acceptance.

        Returns:
            A quality assessment used by LangGraph routing.
        """
        image_bytes = page_image_path.read_bytes()
        prompt = _build_quality_prompt(native_result)

        response = await asyncio.to_thread(self._generate_quality_verdict, image_bytes, prompt)
        verdict = response.parsed or GeminiQualityVerdict(content_makes_sense=False, score=0.0, reasons=["empty Gemini quality verdict"])
        score = max(0.0, min(1.0, verdict.score))
        status = "accepted" if verdict.content_makes_sense and score >= threshold else "fallback"
        reasons = verdict.reasons or ([] if status == "accepted" else ["Gemini rejected Docling extraction"])
        return PageQualityAssessment(score=score, status=status, reasons=reasons)

    async def reconstruct_page(
        self,
        *,
        page_image_path: Path,
        page_number: int,
        native_result: ProviderPageResult | None,
        ocr_result: ProviderPageResult | None,
    ) -> ProviderPageResult:
        """Reconstruct page structure using Gemini's structured output mode.

        Args:
            page_image_path: Path to the rendered page PNG.
            page_number: One-based page number.
            native_result: Docling tool output, if any, for context.
            ocr_result: OCR tool output, if any, for context.

        Returns:
            A normalized provider result mapped from Gemini's structured response.
        """
        with Image.open(page_image_path) as image:
            width, height = image.size

        image_bytes = page_image_path.read_bytes()
        prompt = _build_reconstruction_prompt(native_result, ocr_result)

        response = await asyncio.to_thread(self._generate_reconstruction, image_bytes, prompt)
        reconstruction = response.parsed or GeminiPageReconstruction(blocks=[])
        return map_gemini_reconstruction(reconstruction, page_number, width, height)

    def _generate_quality_verdict(self, image_bytes: bytes, prompt: str) -> types.GenerateContentResponse:
        return self._client.models.generate_content(
            model=self._model,
            contents=[types.Part.from_bytes(data=image_bytes, mime_type="image/png"), prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=GeminiQualityVerdict,
            ),
        )

    def _generate_agent_decision(self, image_bytes: bytes, prompt: str) -> types.GenerateContentResponse:
        return self._client.models.generate_content(
            model=self._model,
            contents=[types.Part.from_bytes(data=image_bytes, mime_type="image/png"), prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=AgentDecision,
            ),
        )

    def _generate_reconstruction(self, image_bytes: bytes, prompt: str) -> types.GenerateContentResponse:
        return self._client.models.generate_content(
            model=self._model,
            contents=[types.Part.from_bytes(data=image_bytes, mime_type="image/png"), prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=GeminiPageReconstruction,
            ),
        )
