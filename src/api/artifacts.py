"""Local run/page artifact endpoints.

These are simple local-development file endpoints with no authentication, as
specified for the MVP.
"""

import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse

from src.core.config import Settings, get_settings
from src.infrastructure.storage.local_runs import RunStorage

router = APIRouter(prefix="/v1/runs")


def _storage_for(run_id: str, settings: Settings) -> RunStorage:
    storage = RunStorage(settings.run_data_dir, run_id)
    if not storage.run_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return storage


@router.get("/{run_id}/pages/{page_number}/annotated.png")
async def get_annotated_page(run_id: str, page_number: int, settings: Settings = Depends(get_settings)) -> FileResponse:
    """Return the bounding-box-annotated PNG for one page."""
    storage = _storage_for(run_id, settings)
    path = storage.annotated_png(page_number)
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"Annotated image for page {page_number} not found.")
    return FileResponse(path, media_type="image/png")


@router.get("/{run_id}/pages/{page_number}/page.png")
async def get_raw_page(run_id: str, page_number: int, settings: Settings = Depends(get_settings)) -> FileResponse:
    """Return the raw rendered PNG for one page."""
    storage = _storage_for(run_id, settings)
    path = storage.page_png(page_number)
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"Rendered image for page {page_number} not found.")
    return FileResponse(path, media_type="image/png")


@router.get("/{run_id}/pages/{page_number}")
async def get_page_json(run_id: str, page_number: int, settings: Settings = Depends(get_settings)) -> dict:
    """Return the full JSON result for one page."""
    storage = _storage_for(run_id, settings)
    path = storage.page_json(page_number)
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"Result for page {page_number} not found.")
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/{run_id}")
async def get_run_result(run_id: str, settings: Settings = Depends(get_settings)) -> dict:
    """Return the full assembled result for a run."""
    storage = _storage_for(run_id, settings)
    if not storage.result_json.is_file():
        raise HTTPException(status_code=404, detail="Run result is not available yet.")
    return json.loads(storage.result_json.read_text(encoding="utf-8"))


@router.get("/{run_id}/document.md")
async def get_document_markdown(run_id: str, settings: Settings = Depends(get_settings)) -> PlainTextResponse:
    """Return the final assembled document Markdown for a run."""
    storage = _storage_for(run_id, settings)
    if not storage.document_md.is_file():
        raise HTTPException(status_code=404, detail="Document Markdown is not available yet.")
    return PlainTextResponse(storage.document_md.read_text(encoding="utf-8"), media_type="text/markdown")
