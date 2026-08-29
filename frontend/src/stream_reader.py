"""Drains queued NDJSON events from the background fetch thread into session state."""

import queue

from src.state import AppState


def drain_events(event_queue: "queue.Queue[dict]", state: AppState) -> bool:
    """Apply every currently available event to app state without blocking.

    Args:
        event_queue: Queue fed by the background streaming thread.
        state: Mutable app state to update in place.

    Returns:
        True if the stream has closed (successfully or with an error).
    """
    stream_closed = False
    while True:
        try:
            event = event_queue.get_nowait()
        except queue.Empty:
            break
        stream_closed = _apply_event(state, event) or stream_closed
    return stream_closed


def _apply_event(state: AppState, event: dict) -> bool:
    event_type = event.get("type")

    if event_type == "run_started":
        state.run_id = event["run_id"]
        state.page_count = event["page_count"]
        state.run_status = "running"
    elif event_type == "page_started":
        state.current_page_number = event["page_number"]
    elif event_type == "page_completed":
        state.pages[event["page_number"]] = event
        state.completed_pages.add(event["page_number"])
        state.selected_page = event["page_number"]
    elif event_type == "page_failed":
        state.failed_pages[event["page_number"]] = event["error"]
    elif event_type == "run_completed":
        state.run_status = "completed"
        state.run_summary = event
        return True
    elif event_type == "_stream_error":
        state.run_status = "failed"
        state.error_message = event.get("message", "Unknown streaming error.")
        return True
    elif event_type == "_stream_closed":
        return True

    return False
