"""Left-hand annotated page image viewer."""

import streamlit as st


def render_page_image(base_url: str, page: dict, *, draw_bounding_boxes: bool) -> None:
    """Render the annotated (or raw) page image for the selected page.

    Args:
        base_url: Backend base URL used to resolve image endpoint paths.
        page: The page_completed event payload for the selected page.
        draw_bounding_boxes: Whether annotated boxes were requested for this run.
    """
    image_path = page["annotated_image_url"] if draw_bounding_boxes and page.get("annotated_image_url") else page.get("raw_image_url")
    if not image_path:
        st.info("No page image available.")
        return
    st.image(f"{base_url}{image_path}", use_container_width=True)
