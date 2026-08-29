"""Shared pytest fixtures: synthetic PDF builders used across the test suite."""

import io

import pytest
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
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
def not_a_pdf_bytes() -> bytes:
    """Bytes that do not look like a PDF."""
    return b"this is not a pdf file"
