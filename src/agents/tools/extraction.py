"""Extraction tools exposed to the page orchestrator agent."""

from pathlib import Path

from langchain_core.tools import BaseTool, tool

from src.domain.interfaces import NativePageExtractor, OCRPageExtractor
from src.domain.models import ProviderPageResult


def make_docling_extract_page_tool(native_extractor: NativePageExtractor) -> BaseTool:
    """Create the Docling extraction tool bound to the configured provider."""

    @tool
    async def docling_extract_page(pdf_path: str, page_number: int, page_image_path: str) -> ProviderPageResult:
        """Use Docling to extract native PDF text, layout, tables, blocks, and reading order for one page."""
        return await native_extractor.extract_page(
            pdf_path=Path(pdf_path),
            page_number=page_number,
            page_image_path=Path(page_image_path),
        )

    return docling_extract_page


def make_unlimited_ocr_extract_page_tool(ocr_extractor: OCRPageExtractor) -> BaseTool:
    """Create the Unlimited OCR extraction tool bound to the configured provider."""

    @tool
    async def unlimited_ocr_extract_page(page_image_path: str, page_number: int) -> ProviderPageResult:
        """Use Unlimited OCR to extract visible text and text boxes from one rendered page image."""
        return await ocr_extractor.extract_page(
            page_image_path=Path(page_image_path),
            page_number=page_number,
        )

    return unlimited_ocr_extract_page
