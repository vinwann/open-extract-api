"""Builds the small per-page LangGraph state machine.

::

    START -> native_extract -> assess_native --(accepted)--> merge -> validate -> END
                                       |--(fallback)--> ocr -> assess_ocr --(accepted)--> merge
                                       |                              |--(fallback)--> gemini -> merge
                                       |--(no ocr, gemini enabled)--> gemini -> merge

Kept intentionally tiny per spec: one graph, run once per page, seven nodes.
"""

from langgraph.graph import END, StateGraph
from langgraph.graph.state import CompiledStateGraph

from src.agents.nodes.assess_native import assess_native_node
from src.agents.nodes.assess_ocr import assess_ocr_node
from src.agents.nodes.gemini import make_gemini_node
from src.agents.nodes.merge import merge_node
from src.agents.nodes.native import make_native_node
from src.agents.nodes.ocr import make_ocr_node
from src.agents.nodes.validate import validate_node
from src.agents.routing import ROUTE_GEMINI, ROUTE_MERGE, ROUTE_OCR, route_after_native, route_after_ocr
from src.agents.state import PageExtractionState
from src.domain.interfaces import NativePageExtractor, OCRPageExtractor, VisionPageExtractor


def build_page_graph(
    native_extractor: NativePageExtractor,
    ocr_extractor: OCRPageExtractor,
    vlm_extractor: VisionPageExtractor | None,
) -> CompiledStateGraph:
    """Compile the page-extraction state machine.

    Args:
        native_extractor: Native (Docling) extractor.
        ocr_extractor: OCR (RapidOCR) extractor.
        vlm_extractor: Gemini extractor, or None when no API key is
            configured. Routing only reaches the "gemini" node when
            `PageExtractionState.gemini_available` is true, so a None
            extractor here is safe as long as callers keep that flag in sync
            with whether this argument is None.

    Returns:
        A compiled LangGraph ready to `.ainvoke(...)` once per page.
    """
    graph = StateGraph(PageExtractionState)

    graph.add_node("native_extract", make_native_node(native_extractor))
    graph.add_node("assess_native", assess_native_node)
    graph.add_node("ocr", make_ocr_node(ocr_extractor))
    graph.add_node("assess_ocr", assess_ocr_node)
    graph.add_node("gemini", make_gemini_node(vlm_extractor))
    graph.add_node("merge", merge_node)
    graph.add_node("validate", validate_node)

    graph.set_entry_point("native_extract")
    graph.add_edge("native_extract", "assess_native")
    graph.add_conditional_edges("assess_native", route_after_native, {ROUTE_MERGE: "merge", ROUTE_OCR: "ocr", ROUTE_GEMINI: "gemini"})
    graph.add_edge("ocr", "assess_ocr")
    graph.add_conditional_edges("assess_ocr", route_after_ocr, {ROUTE_MERGE: "merge", ROUTE_GEMINI: "gemini"})
    graph.add_edge("gemini", "merge")
    graph.add_edge("merge", "validate")
    graph.add_edge("validate", END)

    return graph.compile()
