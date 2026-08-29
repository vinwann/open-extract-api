"""Right-hand Markdown / Text / JSON result tabs."""

import streamlit as st


def render_result_tabs(page: dict) -> None:
    """Render the Markdown, plain text, and JSON views for the selected page.

    Args:
        page: The page_completed event payload for the selected page.
    """
    markdown_tab, text_tab, json_tab = st.tabs(["Markdown", "Text Output", "Page JSON"])

    with markdown_tab:
        st.markdown(page.get("markdown") or "*No Markdown extracted.*", unsafe_allow_html=True)

    with text_tab:
        st.text(page.get("text") or "")

    with json_tab:
        st.json(page)
