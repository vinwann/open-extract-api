"""Docling-backed native page extractor.

The `DocumentConverter` loads model weights lazily on first use and is
expensive to construct, so one instance is shared across all pages/requests
instead of being recreated per page.
"""

import asyncio
from pathlib import Path
from threading import Lock

from docling.document_converter import DocumentConverter
from docling_core.types.doc.document import DoclingDocument
from PIL import Image

from src.core.exceptions import PageExtractionError
from src.domain.models import ProviderPageResult
from src.infrastructure.docling.mapper import map_docling_page

_converter: DocumentConverter | None = None
_converter_lock = Lock()


def _get_converter() -> DocumentConverter:
    global _converter
    if _converter is None:
        with _converter_lock:
            if _converter is None:
                _converter = DocumentConverter()
    return _converter


class DoclingPageExtractor:
    """Native extractor backed by Docling, scoped to a single page per call."""

    async def extract_page(self, *, pdf_path: Path, page_number: int, page_image_path: Path) -> ProviderPageResult:
        """Extract structured content for one PDF page using Docling.

        Args:
            pdf_path: Path to the source PDF.
            page_number: One-based page number to extract.
            page_image_path: Path to the already-rendered page PNG, used to
                establish the canonical pixel coordinate space.

        Returns:
            A normalized provider result with canonical blocks and text.

        Raises:
            PageExtractionError: If Docling fails to convert the page.
        """
        with Image.open(page_image_path) as image:
            rendered_width, rendered_height = image.size

        try:
            document = await asyncio.to_thread(self._convert, pdf_path, page_number)
        except Exception as exc:
            raise PageExtractionError("PAGE_EXTRACTION_FAILED", f"Docling failed to extract page {page_number}.") from exc

        return map_docling_page(document, page_number, rendered_width, rendered_height)

    @staticmethod
    def _convert(pdf_path: Path, page_number: int) -> DoclingDocument:
        converter = _get_converter()
        result = converter.convert(pdf_path, page_range=(page_number, page_number))
        return result.document
