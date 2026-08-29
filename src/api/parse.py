"""POST /v1/parse/stream — upload a PDF and stream page-by-page results.

This route only handles HTTP concerns: validating the upload and turning the
parsing service's event stream into NDJSON. Orchestration lives in
`PDFParsingService`.
"""

import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from src.application.parsing_service import PDFParsingService
from src.core.config import Settings, get_settings
from src.core.dependencies import get_parsing_service
from src.core.exceptions import InvalidUploadError
from src.domain.models import ParseOptions
from src.infrastructure.pdf.inspector import validate_pdf_signature

router = APIRouter(prefix="/v1")


def _validate_upload(file: UploadFile, data: bytes, settings: Settings) -> None:
    if not (file.filename or "").lower().endswith(".pdf"):
        raise InvalidUploadError("Only PDF files are accepted.")

    max_size_bytes = settings.max_upload_size_mb * 1024 * 1024
    if len(data) > max_size_bytes:
        raise InvalidUploadError(f"File exceeds the maximum upload size of {settings.max_upload_size_mb}MB.")

    validate_pdf_signature(data)


@router.post("/parse/stream")
async def parse_stream(
    file: UploadFile,
    enable_ocr_fallback: bool = Form(True),
    enable_gemini_fallback: bool = Form(True),
    draw_bounding_boxes: bool = Form(True),
    first_page: int | None = Form(None),
    last_page: int | None = Form(None),
    quality_threshold: float | None = Form(None),
    parsing_service: PDFParsingService = Depends(get_parsing_service),
    settings: Settings = Depends(get_settings),
) -> StreamingResponse:
    """Accept a PDF upload and stream NDJSON page results as they complete."""
    data = await file.read()

    try:
        _validate_upload(file, data, settings)
    except InvalidUploadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    options = ParseOptions(
        enable_ocr_fallback=enable_ocr_fallback,
        enable_gemini_fallback=enable_gemini_fallback,
        draw_bounding_boxes=draw_bounding_boxes,
        first_page=first_page,
        last_page=last_page,
        quality_threshold=quality_threshold,
    )

    async def event_stream() -> AsyncIterator[str]:
        async for event in parsing_service.process_pdf(data, file.filename or "document.pdf", options):
            yield json.dumps(event.model_dump()) + "\n"

    return StreamingResponse(event_stream(), media_type="application/x-ndjson")
