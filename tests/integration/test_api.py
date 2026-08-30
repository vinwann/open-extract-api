"""API-level tests for health, upload validation, and NDJSON streaming."""

import json

from fastapi.testclient import TestClient

from src.main import app

client = TestClient(app)


def test_health_returns_ok() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_parse_stream_rejects_non_pdf_upload(not_a_pdf_bytes: bytes) -> None:
    response = client.post("/v1/parse/stream", files={"file": ("not_a_pdf.txt", not_a_pdf_bytes, "text/plain")})

    assert response.status_code == 400


def test_parse_stream_rejects_pdf_extension_with_bad_signature() -> None:
    response = client.post("/v1/parse/stream", files={"file": ("fake.pdf", b"not really a pdf", "application/pdf")})

    assert response.status_code == 400


def test_parse_stream_emits_full_ndjson_event_sequence(simple_text_pdf_bytes: bytes) -> None:
    response = client.post("/v1/parse/stream", files={"file": ("sample.pdf", simple_text_pdf_bytes, "application/pdf")})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-ndjson")

    lines = [line for line in response.text.strip().split("\n") if line]
    events = [json.loads(line) for line in lines]
    event_types = [event["type"] for event in events]

    assert event_types[0] == "run_started"
    assert event_types[-1] == "run_completed"
    assert "page_started" in event_types
    assert "page_completed" in event_types

    run_started = events[0]
    assert run_started["page_count"] == 1
    run_id = run_started["run_id"]

    page_completed = next(event for event in events if event["type"] == "page_completed")
    assert page_completed["page_number"] == 1
    assert page_completed["width"] > 0
    assert page_completed["annotated_image_url"] == f"/v1/runs/{run_id}/pages/1/annotated.png"

    run_completed = events[-1]
    assert run_completed["pages_completed"] == 1
    assert run_completed["pages_failed"] == 0


def test_artifact_endpoints_serve_generated_files(simple_text_pdf_bytes: bytes) -> None:
    stream_response = client.post("/v1/parse/stream", files={"file": ("sample.pdf", simple_text_pdf_bytes, "application/pdf")})
    events = [json.loads(line) for line in stream_response.text.strip().split("\n") if line]
    run_id = events[0]["run_id"]

    annotated_response = client.get(f"/v1/runs/{run_id}/pages/1/annotated.png")
    assert annotated_response.status_code == 200
    assert annotated_response.headers["content-type"] == "image/png"

    raw_response = client.get(f"/v1/runs/{run_id}/pages/1/page.png")
    assert raw_response.status_code == 200

    page_json_response = client.get(f"/v1/runs/{run_id}/pages/1")
    assert page_json_response.status_code == 200
    assert page_json_response.json()["page_number"] == 1

    run_response = client.get(f"/v1/runs/{run_id}")
    assert run_response.status_code == 200

    document_response = client.get(f"/v1/runs/{run_id}/document.md")
    assert document_response.status_code == 200


def test_run_not_found_returns_404() -> None:
    response = client.get("/v1/runs/run_does_not_exist/pages/1")
    assert response.status_code == 404


def test_scanned_page_falls_back_to_real_ocr(scanned_page_pdf_bytes: bytes) -> None:
    """A page with no native text layer should be routed through the OCR fallback for real."""
    response = client.post("/v1/parse/stream", files={"file": ("scanned.pdf", scanned_page_pdf_bytes, "application/pdf")})

    events = [json.loads(line) for line in response.text.strip().split("\n") if line]
    page_completed = next(event for event in events if event["type"] == "page_completed")

    assert page_completed["processing"]["ocr_used"] is True
    assert page_completed["processing"]["native_used"] is True
    assert "scanned page sample text" in page_completed["text"].lower()
    assert page_completed["quality"]["reasons"]
