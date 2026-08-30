"""Builds the small per-page LangGraph state machine.

::

    START -> agent_orchestrator -> validate -> END

The orchestrator runs a constrained agent loop for one page. Gemini chooses
the next tool/action from the prompt, while Python executes Docling,
Unlimited OCR, or reconstruction and feeds observations back into the loop.
"""

from langgraph.graph import END, StateGraph
from langgraph.graph.state import CompiledStateGraph

from src.agents.nodes.orchestrator import make_orchestrator_node
from src.agents.nodes.validate import validate_node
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
            configured. When this is unavailable, the orchestrator falls back
            to the deterministic Docling/OCR path.

    Returns:
        A compiled LangGraph ready to run the agentic loop once per page.
    """
    graph = StateGraph(PageExtractionState)

    graph.add_node("agent_orchestrator", make_orchestrator_node(native_extractor, ocr_extractor, vlm_extractor))
    graph.add_node("validate", validate_node)

    graph.set_entry_point("agent_orchestrator")
    graph.add_edge("agent_orchestrator", "validate")
    graph.add_edge("validate", END)

    return graph.compile()
