"""Tests for NDJSON streaming event serialization."""

import json

from src.domain.events import PageErrorDetail, PageFailedEvent, PageStartedEvent, RunCompletedEvent, RunStartedEvent


def test_run_started_serializes_to_one_json_line() -> None:
    event = RunStartedEvent(run_id="run_abc", filename="sample.pdf", page_count=3)
    line = json.dumps(event.model_dump())

    parsed = json.loads(line)
    assert parsed == {"type": "run_started", "run_id": "run_abc", "filename": "sample.pdf", "page_count": 3}
    assert "\n" not in line


def test_page_started_has_type_discriminator() -> None:
    event = PageStartedEvent(run_id="run_abc", page_number=1)
    assert json.loads(json.dumps(event.model_dump()))["type"] == "page_started"


def test_page_failed_carries_error_code_and_message() -> None:
    event = PageFailedEvent(run_id="run_abc", page_number=4, error=PageErrorDetail(code="PAGE_EXTRACTION_FAILED", message="Unable to extract page."))
    parsed = json.loads(json.dumps(event.model_dump()))

    assert parsed["error"] == {"code": "PAGE_EXTRACTION_FAILED", "message": "Unable to extract page."}


def test_run_completed_reports_counts() -> None:
    event = RunCompletedEvent(run_id="run_abc", page_count=3, pages_completed=2, pages_failed=1, duration_ms=1200)
    parsed = json.loads(json.dumps(event.model_dump()))

    assert parsed["pages_completed"] == 2
    assert parsed["pages_failed"] == 1
