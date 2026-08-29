"""HTTP client for the extraction backend.

The only integration point with the backend is this module — the frontend
never imports extraction code directly, only the FastAPI NDJSON contract.
"""

import json
import queue
from collections.abc import Iterator

import httpx


def stream_parse(
    base_url: str,
    filename: str,
    file_bytes: bytes,
    *,
    enable_ocr_fallback: bool,
    enable_gemini_fallback: bool,
    draw_bounding_boxes: bool,
) -> Iterator[dict]:
    """Upload a PDF and yield NDJSON events from ``POST /v1/parse/stream`` as they arrive.

    Args:
        base_url: Backend base URL, e.g. ``http://127.0.0.1:8000``.
        filename: Original filename of the uploaded PDF.
        file_bytes: Raw PDF bytes.
        enable_ocr_fallback: Whether OCR fallback should be requested.
        enable_gemini_fallback: Whether Gemini fallback should be requested.
        draw_bounding_boxes: Whether annotated preview images should be generated.

    Yields:
        One parsed JSON event dict per NDJSON line.
    """
    data = {
        "enable_ocr_fallback": str(enable_ocr_fallback).lower(),
        "enable_gemini_fallback": str(enable_gemini_fallback).lower(),
        "draw_bounding_boxes": str(draw_bounding_boxes).lower(),
    }
    files = {"file": (filename, file_bytes, "application/pdf")}

    with httpx.Client(timeout=None) as client, client.stream("POST", f"{base_url}/v1/parse/stream", data=data, files=files) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if line:
                yield json.loads(line)


def run_stream_in_background(
    base_url: str,
    filename: str,
    file_bytes: bytes,
    *,
    enable_ocr_fallback: bool,
    enable_gemini_fallback: bool,
    draw_bounding_boxes: bool,
    event_queue: "queue.Queue[dict]",
) -> None:
    """Run `stream_parse` to completion, pushing each event onto a queue.

    Intended to be the target of a background thread so the Streamlit main
    thread can keep polling the queue and stay responsive.

    Args:
        base_url: Backend base URL.
        filename: Original filename of the uploaded PDF.
        file_bytes: Raw PDF bytes.
        enable_ocr_fallback: Whether OCR fallback should be requested.
        enable_gemini_fallback: Whether Gemini fallback should be requested.
        draw_bounding_boxes: Whether annotated preview images should be generated.
        event_queue: Queue to push parsed events onto; a final
            ``{"type": "_stream_closed"}`` sentinel is always pushed, even on error.
    """
    try:
        for event in stream_parse(
            base_url,
            filename,
            file_bytes,
            enable_ocr_fallback=enable_ocr_fallback,
            enable_gemini_fallback=enable_gemini_fallback,
            draw_bounding_boxes=draw_bounding_boxes,
        ):
            event_queue.put(event)
    except Exception as exc:  # noqa: BLE001
        event_queue.put({"type": "_stream_error", "message": str(exc)})
    finally:
        event_queue.put({"type": "_stream_closed"})
