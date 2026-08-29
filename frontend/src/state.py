"""Frontend session state.

A single `AppState` instance is stored in `st.session_state`, persisting
across Streamlit reruns within one browser session.
"""

import queue
from dataclasses import dataclass, field

import streamlit as st

_STATE_KEY = "app_state"


@dataclass
class AppState:
    """All state needed to render the current run's progress and results."""

    run_id: str | None = None
    filename: str | None = None
    page_count: int = 0
    current_page_number: int = 0
    selected_page: int = 1
    run_status: str = "idle"  # idle | running | completed | failed
    run_summary: dict | None = None
    error_message: str | None = None
    draw_bounding_boxes: bool = True

    pages: dict[int, dict] = field(default_factory=dict)
    completed_pages: set[int] = field(default_factory=set)
    failed_pages: dict[int, dict] = field(default_factory=dict)

    event_queue: "queue.Queue[dict] | None" = None
    worker_started: bool = False

    def reset_for_new_run(self, filename: str, *, draw_bounding_boxes: bool) -> None:
        """Clear all per-run fields to start processing a new upload.

        Args:
            filename: The name of the newly uploaded file.
            draw_bounding_boxes: Whether this run was started with bbox drawing enabled.
        """
        self.run_id = None
        self.filename = filename
        self.page_count = 0
        self.current_page_number = 0
        self.selected_page = 1
        self.run_status = "running"
        self.run_summary = None
        self.error_message = None
        self.draw_bounding_boxes = draw_bounding_boxes
        self.pages = {}
        self.completed_pages = set()
        self.failed_pages = {}
        self.event_queue = queue.Queue()
        self.worker_started = False


def get_state() -> AppState:
    """Return the current session's AppState, creating it on first access."""
    if _STATE_KEY not in st.session_state:
        st.session_state[_STATE_KEY] = AppState()
    return st.session_state[_STATE_KEY]
