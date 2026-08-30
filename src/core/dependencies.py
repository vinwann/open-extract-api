"""FastAPI dependency factories.

Heavy models (Docling, RapidOCR) are module-level singletons in their own
provider modules, so constructing a fresh service graph per call here is
cheap; `lru_cache` still keeps a single shared instance across requests.
"""

from functools import lru_cache

from src.agents.graph import build_page_graph
from src.application.page_pipeline import PagePipeline
from src.application.parsing_service import PDFParsingService
from src.core.config import get_settings
from src.infrastructure.docling.provider import DoclingPageExtractor
from src.infrastructure.gemini.provider import GeminiPageExtractor
from src.infrastructure.unlimited_ocr.provider import UnlimitedOCRPageExtractor


@lru_cache
def get_parsing_service() -> PDFParsingService:
    """Return the shared PDF parsing service instance."""
    settings = get_settings()

    native_extractor = DoclingPageExtractor()
    ocr_extractor = UnlimitedOCRPageExtractor()
    gemini_available = settings.gemini_fallback_available
    vlm_extractor = GeminiPageExtractor(settings.gemini_api_key, settings.gemini_model) if gemini_available else None

    page_graph = build_page_graph(native_extractor, ocr_extractor, vlm_extractor)
    pipeline = PagePipeline(page_graph, settings, gemini_available=gemini_available)
    return PDFParsingService(pipeline, settings)
