"""Tests for the deterministic page-quality gate."""

from src.domain.models import BlockProvenance, DocumentBlock, ProviderPageResult, TableCell, TableData
from src.domain.quality import assess_quality

_PROV = BlockProvenance(provider="docling")


def test_empty_extraction_routes_to_fallback() -> None:
    result = ProviderPageResult(provider="docling", blocks=[], text="")
    assessment = assess_quality(result, threshold=0.85)

    assert assessment.status == "fallback"
    assert assessment.score == 0.0
    assert "empty extraction" in assessment.reasons


def test_healthy_text_with_blocks_is_accepted() -> None:
    block = DocumentBlock(
        id="b0", type="paragraph", page_number=1, reading_order=0, text="Enough readable text to pass quality checks.", provenance=_PROV
    )
    result = ProviderPageResult(provider="docling", blocks=[block], text="Enough readable text to pass quality checks.")
    assessment = assess_quality(result, threshold=0.85)

    assert assessment.status == "accepted"
    assert assessment.score == 1.0


def test_incomplete_table_lowers_score_and_reports_reason() -> None:
    block = DocumentBlock(
        id="b0",
        type="table",
        page_number=1,
        reading_order=0,
        table=TableData(rows=2, columns=2, cells=[[TableCell(text="a"), TableCell(text="b")]]),
        provenance=_PROV,
    )
    result = ProviderPageResult(provider="docling", blocks=[block], text="a b table content that is long enough to pass length checks")
    assessment = assess_quality(result, threshold=0.85)

    assert "table cells incomplete" in assessment.reasons
    assert assessment.score < 1.0
