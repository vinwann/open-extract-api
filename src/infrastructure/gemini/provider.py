"""Gemini VLM fallback extractor.

Only reached when both native (Docling) and OCR extraction failed the
quality gate, table/form structure is ambiguous, or reading order could not
be recovered. Gemini receives the page image plus prior native/OCR text and
is asked to return structured blocks (never asked to produce final Markdown
directly — that stays the job of the central Markdown renderer).
"""

import asyncio
from pathlib import Path

from google import genai
from google.genai import types
from PIL import Image

from src.domain.models import ProviderPageResult
from src.infrastructure.gemini.mapper import map_gemini_reconstruction
from src.infrastructure.gemini.schema import GeminiPageReconstruction

_DEFAULT_MODEL = "gemini-2.5-flash"

_PROMPT_TEMPLATE = """You are reconstructing the structure of one scanned/rendered document page image.

Return a list of content blocks covering the entire page, in natural reading order. For each block, set:
- type: one of heading, paragraph, list, table, figure, key_value
- text: the exact visible text for non-table blocks (omit for tables/figures with no caption)
- level: heading level (1-6), only for headings
- items: list item strings, only for list blocks
- table_rows / table_columns / table_cells: only for table blocks; table_cells is a 2D grid, one entry per HTML row, \
preserving row/column order and blank cells exactly as shown — never invent a value that is not visible
- nx0/ny0/nx1/ny1: the block's bounding box as a fraction (0.0-1.0) of the page width/height, top-left origin, \
if you can estimate it; omit if unsure

Two prior (possibly incomplete or wrong) extraction attempts are provided below for context only — verify them \
against the image rather than trusting them:

--- Native extraction attempt ---
{native_text}

--- OCR extraction attempt ---
{ocr_text}
"""


def _build_prompt(native_result: ProviderPageResult | None, ocr_result: ProviderPageResult | None) -> str:
    return _PROMPT_TEMPLATE.format(
        native_text=(native_result.text if native_result and native_result.text.strip() else "(none)"),
        ocr_text=(ocr_result.text if ocr_result and ocr_result.text.strip() else "(none)"),
    )


class GeminiPageExtractor:
    """VLM-backed reconstruction extractor used as the last-resort fallback."""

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
            native_result: Prior native extraction result, if any, for context.
            ocr_result: Prior OCR extraction result, if any, for context.

        Returns:
            A normalized provider result mapped from Gemini's structured response.
        """
        with Image.open(page_image_path) as image:
            width, height = image.size

        image_bytes = page_image_path.read_bytes()
        prompt = _build_prompt(native_result, ocr_result)

        response = await asyncio.to_thread(self._generate, image_bytes, prompt)
        reconstruction = response.parsed or GeminiPageReconstruction(blocks=[])
        return map_gemini_reconstruction(reconstruction, page_number, width, height)

    def _generate(self, image_bytes: bytes, prompt: str) -> types.GenerateContentResponse:
        return self._client.models.generate_content(
            model=self._model,
            contents=[types.Part.from_bytes(data=image_bytes, mime_type="image/png"), prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=GeminiPageReconstruction,
            ),
        )
