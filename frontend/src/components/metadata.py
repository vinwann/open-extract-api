"""Page and run metadata display: quality, provider path, duration, fallback reasons."""

import streamlit as st


def render_page_metadata(page: dict, page_count: int) -> None:
    """Render per-page processing metadata below the viewer.

    Args:
        page: The page_completed event payload for the selected page.
        page_count: Total number of pages in the run.
    """
    processing = page.get("processing", {})
    quality = page.get("quality", {})

    st.caption(f"Page {page['page_number']} / {page_count}")

    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Quality", f"{quality.get('score', 0):.2f}")
    col2.metric("Native", processing.get("native_parser") or "-")
    col3.metric("OCR", "Used" if processing.get("ocr_used") else "Not used")
    col4.metric("Gemini", "Used" if processing.get("vlm_used") else "Not used")
    col5.metric("Duration", f"{(page.get('duration_ms') or 0) / 1000:.1f}s")

    if quality.get("reasons"):
        st.warning("Fallback reason(s):\n" + "\n".join(f"- {reason}" for reason in quality["reasons"]))


def render_run_progress(state) -> None:  # noqa: ANN001
    """Render the run's overall progress bar and status caption.

    Args:
        state: The current AppState.
    """
    if state.page_count:
        done = len(state.completed_pages) + len(state.failed_pages)
        st.progress(min(done / state.page_count, 1.0), text=f"Processing page {min(done + 1, state.page_count)} of {state.page_count}")

    if state.run_status == "completed" and state.run_summary:
        summary = state.run_summary
        st.success(
            f"Run complete: {summary['pages_completed']} completed, {summary['pages_failed']} failed, in {summary['duration_ms'] / 1000:.1f}s."
        )
    elif state.run_status == "failed":
        st.error(f"Run failed: {state.error_message}")

    if state.failed_pages:
        for page_number, error in state.failed_pages.items():
            st.error(f"Page {page_number} failed: {error.get('message')}")
