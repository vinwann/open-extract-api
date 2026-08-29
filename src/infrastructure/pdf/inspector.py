"""PDF inspection: signature validation and page counting."""

from pathlib import Path

import pypdfium2 as pdfium

from src.core.exceptions import InvalidUploadError

_PDF_MAGIC = b"%PDF-"


def validate_pdf_signature(data: bytes) -> None:
    """Validate that bytes look like a PDF file.

    Args:
        data: The first bytes of the uploaded file.

    Raises:
        InvalidUploadError: If the data does not start with the PDF magic bytes.
    """
    if not data.startswith(_PDF_MAGIC):
        raise InvalidUploadError("Uploaded file is not a valid PDF.")


def get_page_count(pdf_path: Path) -> int:
    """Return the number of pages in a PDF.

    Args:
        pdf_path: Path to the PDF on disk.

    Returns:
        The page count.
    """
    pdf = pdfium.PdfDocument(str(pdf_path))
    try:
        return len(pdf)
    finally:
        pdf.close()
