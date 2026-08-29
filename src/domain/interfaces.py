"""Provider protocols.

Extraction providers (Docling, Unlimited OCR, Gemini) implement these
protocols so the page pipeline can stay agnostic of provider SDK types.
"""

from pathlib import Path
from typing import Protocol

from src.domain.models import ProviderPageResult


class NativePageExtractor(Protocol):
    """A native/digital-PDF text and layout extractor, e.g. Docling."""

    async def extract_page(self, *, pdf_path: Path, page_number: int, page_image_path: Path) -> ProviderPageResult:
        """Extract structured content for one page of a PDF.

        Args:
            pdf_path: Path to the source PDF on disk.
            page_number: One-based page number to extract.
            page_image_path: Path to the already-rendered page PNG, used to
                establish the canonical bbox coordinate space.

        Returns:
            A normalized provider result with canonical blocks and text.
        """
        ...


class OCRPageExtractor(Protocol):
    """An image-based OCR extractor used as a fallback."""

    async def extract_page(self, *, page_image_path: Path, page_number: int) -> ProviderPageResult:
        """Extract structured content from a rendered page image via OCR.

        Args:
            page_image_path: Path to the rendered page PNG.
            page_number: One-based page number.

        Returns:
            A normalized provider result with canonical blocks and text.
        """
        ...


class VisionPageExtractor(Protocol):
    """A vision-language-model extractor used as a last-resort fallback."""

    async def reconstruct_page(
        self,
        *,
        page_image_path: Path,
        page_number: int,
        native_result: ProviderPageResult | None,
        ocr_result: ProviderPageResult | None,
    ) -> ProviderPageResult:
        """Reconstruct page structure using a vision-language model.

        Args:
            page_image_path: Path to the rendered page PNG.
            page_number: One-based page number.
            native_result: Prior native extraction result, if any, for context.
            ocr_result: Prior OCR extraction result, if any, for context.

        Returns:
            A normalized provider result with canonical blocks and text.
        """
        ...
