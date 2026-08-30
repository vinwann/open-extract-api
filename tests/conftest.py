"""Shared pytest fixtures: synthetic PDF builders used across the test suite."""

import io

import pytest
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle


@pytest.fixture
def simple_text_pdf_bytes() -> bytes:
    """A one-page PDF with a heading and a paragraph."""
    buffer = io.BytesIO()
    doc_canvas = canvas.Canvas(buffer, pagesize=letter)
    _, height = letter
    doc_canvas.setFont("Helvetica-Bold", 18)
    doc_canvas.drawString(72, height - 72, "Wire Transfer Instructions")
    doc_canvas.setFont("Helvetica", 11)
    doc_canvas.drawString(72, height - 100, "Please use the following banking details.")
    doc_canvas.save()
    return buffer.getvalue()


@pytest.fixture
def multi_page_pdf_bytes() -> bytes:
    """A three-page PDF, each page with distinct text."""
    buffer = io.BytesIO()
    doc_canvas = canvas.Canvas(buffer, pagesize=letter)
    for i in range(1, 4):
        doc_canvas.setFont("Helvetica", 14)
        doc_canvas.drawString(72, 700, f"Page {i} content")
        doc_canvas.showPage()
    doc_canvas.save()
    return buffer.getvalue()


@pytest.fixture
def bank_form_pdf_bytes() -> bytes:
    """A one-page PDF containing a bordered table, similar to a bank form."""
    buffer = io.BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=letter)
    data = [
        ["Name of Bank:", ""],
        ["ABA Number:", ""],
        ["Account Name:", ""],
        ["Account Number:", ""],
    ]
    table = Table(data)
    table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 1, colors.black)]))
    document.build([table])
    return buffer.getvalue()


@pytest.fixture
def scanned_page_pdf_bytes() -> bytes:
    """A one-page PDF with text rendered only as a full-page raster image (no native text layer).

    Forces Docling's native extraction to come back effectively empty, so the
    quality gate routes the page to the OCR fallback. Large text at full page
    resolution keeps it legible to RapidOCR after the PDF-embed/re-render round trip.
    """
    width, height = 1700, 2200
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=60)
    draw.text((100, 100), "Scanned Page Sample Text", fill="black", font=font)
    draw.text((100, 220), "This page has no native text layer at all.", fill="black", font=font)

    buffer = io.BytesIO()
    doc_canvas = canvas.Canvas(buffer, pagesize=letter)
    page_width, page_height = letter
    doc_canvas.drawImage(ImageReader(image), 0, 0, width=page_width, height=page_height)
    doc_canvas.save()
    return buffer.getvalue()


@pytest.fixture
def not_a_pdf_bytes() -> bytes:
    """Bytes that do not look like a PDF."""
    return b"this is not a pdf file"
