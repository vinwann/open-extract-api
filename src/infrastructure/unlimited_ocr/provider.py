"""RapidOCR-backed OCR page extractor ("Unlimited OCR" fallback).

RapidOCR is a permissively licensed, fully local OCR engine — no per-request
API limits, hence "unlimited". The engine loads its detection/classification/
recognition models lazily on first use and is expensive to construct, so one
instance is shared across all pages/requests instead of being recreated per page.
"""

import asyncio
from pathlib import Path
from threading import Lock

from PIL import Image

from src.domain.models import ProviderPageResult
from src.infrastructure.unlimited_ocr.mapper import map_ocr_result

_engine = None
_engine_lock = Lock()


def _get_engine():  # noqa: ANN202
    global _engine
    if _engine is None:
        with _engine_lock:
            if _engine is None:
                from rapidocr import RapidOCR

                _engine = RapidOCR()
    return _engine


class UnlimitedOCRPageExtractor:
    """Fallback extractor backed by RapidOCR, run on the rendered page image."""

    async def extract_page(self, *, page_image_path: Path, page_number: int) -> ProviderPageResult:
        """Run OCR over a rendered page image and map it to canonical blocks.

        Args:
            page_image_path: Path to the rendered page PNG.
            page_number: One-based page number.

        Returns:
            A normalized provider result with one paragraph block per detected text line.
        """
        with Image.open(page_image_path) as image:
            width, height = image.size

        result = await asyncio.to_thread(self._run, page_image_path)
        return map_ocr_result(result.boxes, result.txts, result.scores, page_number, width, height)

    @staticmethod
    def _run(page_image_path: Path):  # noqa: ANN205
        engine = _get_engine()
        return engine(str(page_image_path))
