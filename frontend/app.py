"""Streamlit MVP frontend for the local document extraction service.

Talks to the FastAPI backend only over HTTP (NDJSON streaming), never by
importing extraction code directly. A background thread reads the NDJSON
stream and pushes events onto a queue; the main Streamlit script drains that
queue on every rerun so already-completed pages stay browsable while later
pages keep processing.
"""

import threading
import time

import streamlit as st

from src.api_client import run_stream_in_background
from src.components.metadata import render_page_metadata, render_run_progress
from src.components.page_viewer import render_page_image
from src.components.result_tabs import render_result_tabs
from src.components.upload import render_upload_controls
from src.state import get_state
from src.stream_reader import drain_events

st.set_page_config(page_title="Document Extraction", layout="wide")
st.title("Document Extraction")

state = get_state()

with st.sidebar:
    base_url = st.text_input("Backend URL", value=st.session_state.get("base_url", "http://127.0.0.1:8000"))
    st.session_state["base_url"] = base_url

is_running = state.run_status == "running"
uploaded_file, options, submitted = render_upload_controls(disabled=is_running)

if submitted and uploaded_file is not None:
    state.reset_for_new_run(uploaded_file.name, draw_bounding_boxes=options.draw_bounding_boxes)
    thread = threading.Thread(
        target=run_stream_in_background,
        kwargs={
            "base_url": base_url,
            "filename": uploaded_file.name,
            "file_bytes": uploaded_file.getvalue(),
            "enable_ocr_fallback": options.enable_ocr_fallback,
            "enable_gemini_fallback": options.enable_gemini_fallback,
            "draw_bounding_boxes": options.draw_bounding_boxes,
            "event_queue": state.event_queue,
        },
        daemon=True,
    )
    thread.start()
    state.worker_started = True
    st.rerun()

if state.worker_started and is_running:
    stream_closed = drain_events(state.event_queue, state)
    render_run_progress(state)
    if not stream_closed:
        time.sleep(0.4)
        st.rerun()
elif state.run_status in ("completed", "failed"):
    render_run_progress(state)

st.divider()

if state.pages:
    page_numbers = sorted(state.pages.keys())
    if state.selected_page not in page_numbers:
        state.selected_page = page_numbers[-1]

    selected_page_number = st.selectbox("Select page", page_numbers, index=page_numbers.index(state.selected_page))
    state.selected_page = selected_page_number
    page = state.pages[selected_page_number]

    left_column, right_column = st.columns(2)
    with left_column:
        render_page_image(base_url, page, draw_bounding_boxes=state.draw_bounding_boxes)
    with right_column:
        render_result_tabs(page)

    render_page_metadata(page, state.page_count or len(page_numbers))
else:
    st.info("Upload a PDF and click Process Document to begin.")
