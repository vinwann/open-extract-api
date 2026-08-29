"""FastAPI dependency factories.

The Docling model itself is a module-level singleton (see
`src.infrastructure.docling.provider`), so constructing a fresh service graph
per call here is cheap; `lru_cache` still keeps a single shared instance.
"""

from functools import lru_cache

from src.application.page_pipeline import PagePipeline
from src.application.parsing_service import PDFParsingService
from src.core.config import get_settings
from src.infrastructure.docling.provider import DoclingPageExtractor


@lru_cache
def get_parsing_service() -> PDFParsingService:
    """Return the shared PDF parsing service instance."""
    settings = get_settings()
    pipeline = PagePipeline(DoclingPageExtractor(), settings)
    return PDFParsingService(pipeline, settings)
