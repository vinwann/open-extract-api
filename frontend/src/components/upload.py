"""Upload + processing-options controls."""

from dataclasses import dataclass

import streamlit as st
from streamlit.runtime.uploaded_file_manager import UploadedFile


@dataclass
class ParseOptions:
    """User-selected processing options for a run."""

    enable_ocr_fallback: bool
    enable_gemini_fallback: bool
    draw_bounding_boxes: bool


def render_upload_controls(*, disabled: bool) -> tuple[UploadedFile | None, ParseOptions, bool]:
    """Render the upload widget, option toggles, and process button.

    Args:
        disabled: Whether the process button should be disabled (e.g. a run
            is already in progress).

    Returns:
        A tuple of (uploaded_file, options, submitted).
    """
    uploaded_file = st.file_uploader("Upload PDF", type=["pdf"])

    col1, col2, col3 = st.columns(3)
    with col1:
        enable_ocr_fallback = st.checkbox("OCR fallback", value=True)
    with col2:
        enable_gemini_fallback = st.checkbox("Gemini fallback", value=True)
    with col3:
        draw_bounding_boxes = st.checkbox("Draw bounding boxes", value=True)

    submitted = st.button("Process Document", disabled=disabled or uploaded_file is None, type="primary")

    options = ParseOptions(
        enable_ocr_fallback=enable_ocr_fallback,
        enable_gemini_fallback=enable_gemini_fallback,
        draw_bounding_boxes=draw_bounding_boxes,
    )
    return uploaded_file, options, submitted
