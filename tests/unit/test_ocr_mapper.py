"""Tests for mapping RapidOCR's raw output into canonical blocks."""

from src.infrastructure.unlimited_ocr.mapper import map_ocr_result


def test_map_ocr_result_returns_empty_when_nothing_detected() -> None:
    result = map_ocr_result(None, None, None, page_number=1, page_width=100, page_height=100)

    assert result.blocks == []
    assert result.text == ""


def test_map_ocr_result_sorts_lines_top_to_bottom() -> None:
    boxes = [
        [[10, 100], [50, 100], [50, 120], [10, 120]],  # lower line
        [[10, 10], [50, 10], [50, 30], [10, 30]],  # upper line
    ]
    texts = ("second line", "first line")
    scores = (0.9, 0.95)

    result = map_ocr_result(boxes, texts, scores, page_number=2, page_width=200, page_height=200)

    assert [block.text for block in result.blocks] == ["first line", "second line"]
    assert result.text == "first line\nsecond line"
    assert all(block.page_number == 2 for block in result.blocks)
    assert all(block.type == "paragraph" for block in result.blocks)
    assert result.blocks[0].provenance.provider == "unlimited_ocr"


def test_map_ocr_result_derives_pixel_and_normalized_bbox() -> None:
    boxes = [[[10, 20], [110, 20], [110, 40], [10, 40]]]
    texts = ("hello",)
    scores = (0.99,)

    result = map_ocr_result(boxes, texts, scores, page_number=1, page_width=200, page_height=100)

    bbox = result.blocks[0].bbox
    assert (bbox.x0, bbox.y0, bbox.x1, bbox.y1) == (10, 20, 110, 40)
    assert round(bbox.nx0, 2) == 0.05
    assert round(bbox.ny1, 2) == 0.4


def test_map_ocr_result_skips_blank_text() -> None:
    boxes = [[[0, 0], [10, 0], [10, 10], [0, 10]]]
    texts = ("   ",)
    scores = (0.5,)

    result = map_ocr_result(boxes, texts, scores, page_number=1, page_width=100, page_height=100)

    assert result.blocks == []
