"""Agentic page extraction orchestrator node.

This node owns the tool loop for one page. Gemini chooses the next action
from a constrained list, while Python executes the actual Docling/OCR/VLM
tools and feeds their outputs back into the next decision.
"""

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from langchain_core.tools import BaseTool

from src.agents.state import PageExtractionState
from src.agents.tools.extraction import make_docling_extract_page_tool, make_unlimited_ocr_extract_page_tool
from src.application.merge import merge_page_results
from src.core.logging import log_event
from src.domain.interfaces import NativePageExtractor, OCRPageExtractor, VisionPageExtractor
from src.domain.models import AgentDecision, AgentToolName, PageQuality, ProcessingInfo, ProviderPageResult
from src.domain.quality import PageQualityAssessment, assess_quality

logger = logging.getLogger(__name__)

_DOC_TOOL: AgentToolName = "docling_extract_page"
_OCR_TOOL: AgentToolName = "unlimited_ocr_extract_page"
_ACCEPT_DOCLING: AgentToolName = "accept_docling_result"
_RECONSTRUCT: AgentToolName = "reconstruct_page"
_FINISH_BEST_EFFORT: AgentToolName = "finish_best_effort"
_MAX_AGENT_STEPS = 5
_LOG_TEXT_PREVIEW_CHARS = 180


@dataclass
class _AgentContext:
    native_result: ProviderPageResult | None
    native_quality: PageQualityAssessment | None
    ocr_result: ProviderPageResult | None
    ocr_quality: PageQualityAssessment | None
    vlm_result: ProviderPageResult | None
    warnings: list[str]
    agent_steps: list[dict[str, str]]

    @classmethod
    def from_state(cls, state: PageExtractionState) -> "_AgentContext":
        return cls(
            native_result=state.get("native_result"),
            native_quality=state.get("native_quality"),
            ocr_result=state.get("ocr_result"),
            ocr_quality=state.get("ocr_quality"),
            vlm_result=state.get("vlm_result"),
            warnings=list(state.get("warnings", [])),
            agent_steps=list(state.get("agent_steps", [])),
        )


def make_orchestrator_node(
    native_extractor: NativePageExtractor,
    ocr_extractor: OCRPageExtractor,
    vlm_extractor: VisionPageExtractor | None,
) -> Any:  # noqa: ANN401
    """Build the agentic orchestration node bound to concrete tools."""
    docling_tool = make_docling_extract_page_tool(native_extractor)
    ocr_tool = make_unlimited_ocr_extract_page_tool(ocr_extractor)

    async def orchestrator_node(state: PageExtractionState) -> dict:
        return await _run_agent_loop(state, docling_tool, ocr_tool, vlm_extractor)

    return orchestrator_node


async def _run_agent_loop(
    state: PageExtractionState,
    docling_tool: BaseTool,
    ocr_tool: BaseTool,
    vlm_extractor: VisionPageExtractor | None,
) -> dict:
    start = time.monotonic()
    if not _can_use_agent(state, vlm_extractor):
        return await _run_deterministic_fallback(state, docling_tool, ocr_tool, start)

    context = _AgentContext.from_state(state)
    for step_number in range(1, _MAX_AGENT_STEPS + 1):
        decision = await _choose_decision(state, context, vlm_extractor)
        context.agent_steps.append(_agent_step(decision))
        _log_agent_decision(state, step_number, decision, _available_tools(state, context.native_result, context.ocr_result))
        context, finished = await _execute_decision(state, context, decision, docling_tool, ocr_tool, vlm_extractor)
        if finished:
            break
    else:
        context.warnings.append("Agent loop reached the maximum step count")

    return _finish_agent_run(state, context, start)


def _can_use_agent(state: PageExtractionState, vlm_extractor: VisionPageExtractor | None) -> bool:
    return state["enable_gemini_fallback"] and state["gemini_available"] and vlm_extractor is not None


async def _choose_decision(
    state: PageExtractionState,
    context: _AgentContext,
    vlm_extractor: VisionPageExtractor,
) -> AgentDecision:
    available_tools = _available_tools(state, context.native_result, context.ocr_result)
    try:
        decision = await vlm_extractor.choose_next_tool(
            page_image_path=Path(state["page_image_path"]),
            page_number=state["page_number"],
            native_result=context.native_result,
            ocr_result=context.ocr_result,
            available_tools=available_tools,
        )
    except Exception as exc:  # noqa: BLE001
        context.warnings.append(f"Gemini orchestrator decision failed: {exc}")
        return _fallback_decision(context.native_result, context.ocr_result, available_tools)

    if decision.tool_name in available_tools:
        return decision

    context.warnings.append(f"Gemini chose unavailable tool/action: {decision.tool_name}")
    return _fallback_decision(context.native_result, context.ocr_result, available_tools)


async def _execute_decision(
    state: PageExtractionState,
    context: _AgentContext,
    decision: AgentDecision,
    docling_tool: BaseTool,
    ocr_tool: BaseTool,
    vlm_extractor: VisionPageExtractor,
) -> tuple[_AgentContext, bool]:
    if decision.tool_name == _DOC_TOOL:
        context.native_result = await _run_docling_tool(state, docling_tool)
        return context, False

    if decision.tool_name == _OCR_TOOL:
        context.ocr_result = await _run_ocr_tool(state, ocr_tool)
        context.ocr_quality = assess_quality(context.ocr_result, threshold=state["ocr_quality_threshold"])
        return context, False

    if decision.tool_name == _ACCEPT_DOCLING:
        context.native_quality = _quality_from_decision(decision, state["native_quality_threshold"])
        return context, True

    if decision.tool_name == _RECONSTRUCT:
        context.vlm_result = await _run_reconstruction(state, context, vlm_extractor)
        return context, True

    return context, True


async def _run_docling_tool(state: PageExtractionState, docling_tool: BaseTool) -> ProviderPageResult:
    start = time.monotonic()
    log_event(
        logger,
        run_id=state["run_id"],
        page=state["page_number"],
        stage="agent_tool_call",
        tool=docling_tool.name,
    )
    result = await docling_tool.ainvoke(
        {
            "pdf_path": state["pdf_path"],
            "page_number": state["page_number"],
            "page_image_path": state["page_image_path"],
        }
    )
    log_event(
        logger,
        run_id=state["run_id"],
        page=state["page_number"],
        stage="agent_tool_docling",
        provider=result.provider,
        duration_ms=int((time.monotonic() - start) * 1000),
        status="completed",
        **_result_log_fields(result),
    )
    return result


async def _run_reconstruction(
    state: PageExtractionState,
    context: _AgentContext,
    vlm_extractor: VisionPageExtractor,
) -> ProviderPageResult | None:
    start = time.monotonic()
    log_event(
        logger,
        run_id=state["run_id"],
        page=state["page_number"],
        stage="agent_tool_call",
        tool=_RECONSTRUCT,
    )
    try:
        result = await vlm_extractor.reconstruct_page(
            page_image_path=Path(state["page_image_path"]),
            page_number=state["page_number"],
            native_result=context.native_result,
            ocr_result=context.ocr_result,
        )
    except Exception as exc:  # noqa: BLE001
        context.warnings.append(f"Gemini reconstruction failed: {exc}")
        return None

    log_event(
        logger,
        run_id=state["run_id"],
        page=state["page_number"],
        stage="agent_reconstruct",
        provider=result.provider,
        duration_ms=int((time.monotonic() - start) * 1000),
        status="completed",
        **_result_log_fields(result),
    )
    return result


def _finish_agent_run(state: PageExtractionState, context: _AgentContext, start: float) -> dict:
    if context.native_result is not None and context.native_quality is None:
        context.native_quality = assess_quality(context.native_result, threshold=state["native_quality_threshold"])
    if context.ocr_result is not None and context.ocr_quality is None:
        context.ocr_quality = assess_quality(context.ocr_result, threshold=state["ocr_quality_threshold"])

    outcome = merge_page_results(
        native_result=context.native_result,
        native_quality=context.native_quality,
        ocr_result=context.ocr_result,
        ocr_quality=context.ocr_quality,
        vlm_result=context.vlm_result,
    )
    log_event(
        logger,
        run_id=state["run_id"],
        page=state["page_number"],
        stage="agent_orchestrator",
        duration_ms=int((time.monotonic() - start) * 1000),
        status=outcome.quality.status,
    )
    return _state_update(
        context.native_result,
        context.native_quality,
        context.ocr_result,
        context.ocr_quality,
        context.vlm_result,
        outcome.result,
        outcome.quality,
        outcome.processing,
        context.warnings,
        context.agent_steps,
    )


async def _run_deterministic_fallback(
    state: PageExtractionState,
    docling_tool: BaseTool,
    ocr_tool: BaseTool,
    start: float,
    *,
    native_result: ProviderPageResult | None = None,
    native_quality: PageQualityAssessment | None = None,
    ocr_result: ProviderPageResult | None = None,
    ocr_quality: PageQualityAssessment | None = None,
    warnings: list[str] | None = None,
    agent_steps: list[dict[str, str]] | None = None,
) -> dict:
    warnings = list(warnings or state.get("warnings", []))
    agent_steps = list(agent_steps or state.get("agent_steps", []))

    if native_result is None:
        native_result = await _run_docling_tool(state, docling_tool)
        agent_steps.append({"tool": _DOC_TOOL, "score": "-", "reasons": "deterministic fallback"})

    native_quality = native_quality or assess_quality(native_result, threshold=state["native_quality_threshold"])
    if native_quality.status != "accepted" and state["enable_ocr_fallback"] and ocr_result is None:
        ocr_result = await _run_ocr_tool(state, ocr_tool)
        ocr_quality = assess_quality(ocr_result, threshold=state["ocr_quality_threshold"])
        agent_steps.append({"tool": _OCR_TOOL, "score": "-", "reasons": "deterministic fallback"})

    outcome = merge_page_results(
        native_result=native_result,
        native_quality=native_quality,
        ocr_result=ocr_result,
        ocr_quality=ocr_quality,
        vlm_result=state.get("vlm_result"),
    )
    log_event(
        logger,
        run_id=state["run_id"],
        page=state["page_number"],
        stage="deterministic_orchestrator_fallback",
        duration_ms=int((time.monotonic() - start) * 1000),
        status=outcome.quality.status,
    )
    return _state_update(
        native_result,
        native_quality,
        ocr_result,
        ocr_quality,
        state.get("vlm_result"),
        outcome.result,
        outcome.quality,
        outcome.processing,
        warnings,
        agent_steps,
    )


async def _run_ocr_tool(state: PageExtractionState, ocr_tool: BaseTool) -> ProviderPageResult:
    start = time.monotonic()
    log_event(
        logger,
        run_id=state["run_id"],
        page=state["page_number"],
        stage="agent_tool_call",
        tool=ocr_tool.name,
    )
    try:
        result = await ocr_tool.ainvoke(
            {
                "page_image_path": state["page_image_path"],
                "page_number": state["page_number"],
            }
        )
        status = "completed"
    except Exception as exc:  # noqa: BLE001
        result = ProviderPageResult(provider="unlimited_ocr", blocks=[], text="", warnings=[f"OCR failed: {exc}"])
        status = "error"
    log_event(
        logger,
        run_id=state["run_id"],
        page=state["page_number"],
        stage="agent_tool_ocr",
        provider="unlimited_ocr",
        duration_ms=int((time.monotonic() - start) * 1000),
        status=status,
        **_result_log_fields(result),
    )
    return result


def _available_tools(state: PageExtractionState, native_result: ProviderPageResult | None, ocr_result: ProviderPageResult | None) -> list[str]:
    if native_result is None:
        return [_DOC_TOOL]

    tools: list[str] = [_ACCEPT_DOCLING, _RECONSTRUCT, _FINISH_BEST_EFFORT]
    if state["enable_ocr_fallback"] and ocr_result is None:
        tools.insert(0, _OCR_TOOL)
    return tools


def _fallback_decision(
    native_result: ProviderPageResult | None,
    ocr_result: ProviderPageResult | None,
    available_tools: list[str],
) -> AgentDecision:
    if native_result is None:
        tool = _DOC_TOOL
    elif ocr_result is None and _OCR_TOOL in available_tools:
        tool = _OCR_TOOL
    elif _RECONSTRUCT in available_tools:
        tool = _RECONSTRUCT
    else:
        tool = _FINISH_BEST_EFFORT
    return AgentDecision(tool_name=tool, score=0.0, reasons=["coerced to allowed next action"])


def _quality_from_decision(decision: AgentDecision, threshold: float) -> PageQualityAssessment:
    score = max(0.0, min(1.0, decision.score))
    status = "accepted" if decision.content_makes_sense and score >= threshold else "fallback"
    return PageQualityAssessment(score=score, status=status, reasons=decision.reasons)


def _agent_step(decision: AgentDecision) -> dict[str, str]:
    return {
        "tool": decision.tool_name,
        "score": f"{max(0.0, min(1.0, decision.score)):.2f}",
        "reasons": "; ".join(decision.reasons) or "-",
    }


def _log_agent_decision(
    state: PageExtractionState,
    step_number: int,
    decision: AgentDecision,
    available_tools: list[str],
) -> None:
    log_event(
        logger,
        run_id=state["run_id"],
        page=state["page_number"],
        stage="agent_decision",
        step=step_number,
        action=decision.tool_name,
        score=f"{max(0.0, min(1.0, decision.score)):.2f}",
        content_makes_sense=decision.content_makes_sense,
        available_tools=",".join(available_tools),
        reasons=_join_for_log(decision.reasons),
    )


def _result_log_fields(result: ProviderPageResult) -> dict[str, object]:
    return {
        "blocks": len(result.blocks),
        "text_chars": len(result.text or ""),
        "warnings": len(result.warnings),
        "text_preview": _preview_for_log(result.text),
    }


def _preview_for_log(text: str) -> str:
    compact = " ".join((text or "").split())
    if not compact:
        return "-"
    if len(compact) <= _LOG_TEXT_PREVIEW_CHARS:
        return compact
    return f"{compact[:_LOG_TEXT_PREVIEW_CHARS]}..."


def _join_for_log(values: list[str]) -> str:
    return ";".join(value.replace("\n", " ") for value in values) or "-"


def _state_update(
    native_result: ProviderPageResult | None,
    native_quality: PageQualityAssessment | None,
    ocr_result: ProviderPageResult | None,
    ocr_quality: PageQualityAssessment | None,
    vlm_result: ProviderPageResult | None,
    final_result: ProviderPageResult,
    final_quality: PageQuality,
    final_processing: ProcessingInfo,
    warnings: list[str],
    agent_steps: list[dict[str, str]],
) -> dict:
    return {
        "native_result": native_result,
        "native_quality": native_quality,
        "ocr_result": ocr_result,
        "ocr_quality": ocr_quality,
        "vlm_result": vlm_result,
        "final_result": final_result,
        "final_quality": final_quality.model_dump(),
        "final_processing": final_processing.model_dump(),
        "warnings": warnings,
        "agent_steps": agent_steps,
    }
