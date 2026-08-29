"""Tests for canonical model helpers, especially bounding-box normalization."""

from src.domain.models import BoundingBox


def test_from_pixels_computes_normalized_coordinates() -> None:
    bbox = BoundingBox.from_pixels(x0=112.0, y0=284.0, x1=844.0, y1=336.0, page_width=1654, page_height=2339)

    assert bbox.x0 == 112.0
    assert bbox.y1 == 336.0
    assert round(bbox.nx0, 4) == 0.0677
    assert round(bbox.ny0, 4) == 0.1214
    assert round(bbox.nx1, 4) == 0.5103
    assert round(bbox.ny1, 3) == 0.144


def test_normalized_coordinates_are_clamped_to_unit_range() -> None:
    bbox = BoundingBox.from_pixels(x0=-10.0, y0=0.0, x1=2000.0, y1=100.0, page_width=1000, page_height=100)

    assert 0.0 <= bbox.nx0 <= 1.0
    assert 0.0 <= bbox.nx1 <= 1.0
    assert bbox.nx0 == 0.0
    assert bbox.nx1 == 1.0
