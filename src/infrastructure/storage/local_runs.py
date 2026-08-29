"""Local filesystem storage for run artifacts.

Layout::

    {run_data_dir}/{run_id}/
        input.pdf
        result.json
        document.md
        pages/
            0001/
                page.png
                annotated.png
                page.json
                page.md
"""

import uuid
from datetime import UTC, datetime
from pathlib import Path


def generate_run_id() -> str:
    """Generate a unique, sortable run identifier."""
    timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    suffix = uuid.uuid4().hex[:8]
    return f"run_{timestamp}_{suffix}"


class RunStorage:
    """Path helper and directory manager for one run's local artifacts."""

    def __init__(self, base_dir: Path, run_id: str) -> None:
        """Initialize storage for a run.

        Args:
            base_dir: Root directory under which all runs are stored.
            run_id: The run's unique identifier.
        """
        self.run_id = run_id
        self.run_dir = base_dir / run_id

    def create(self) -> None:
        """Create the run's directory tree."""
        self.run_dir.mkdir(parents=True, exist_ok=True)

    def _page_dir(self, page_number: int) -> Path:
        return self.run_dir / "pages" / f"{page_number:04d}"

    @property
    def input_pdf(self) -> Path:
        """Path to the saved uploaded PDF."""
        return self.run_dir / "input.pdf"

    @property
    def result_json(self) -> Path:
        """Path to the final assembled result JSON."""
        return self.run_dir / "result.json"

    @property
    def document_md(self) -> Path:
        """Path to the final assembled document Markdown."""
        return self.run_dir / "document.md"

    def page_png(self, page_number: int) -> Path:
        """Path to a page's raw rendered PNG."""
        return self._page_dir(page_number) / "page.png"

    def annotated_png(self, page_number: int) -> Path:
        """Path to a page's bounding-box-annotated PNG."""
        return self._page_dir(page_number) / "annotated.png"

    def page_json(self, page_number: int) -> Path:
        """Path to a page's JSON result."""
        return self._page_dir(page_number) / "page.json"

    def page_md(self, page_number: int) -> Path:
        """Path to a page's Markdown result."""
        return self._page_dir(page_number) / "page.md"

    def ensure_page_dir(self, page_number: int) -> Path:
        """Create (if needed) and return a page's artifact directory."""
        page_dir = self._page_dir(page_number)
        page_dir.mkdir(parents=True, exist_ok=True)
        return page_dir

    def save_upload(self, data: bytes) -> Path:
        """Persist the uploaded PDF bytes to ``input.pdf``.

        Args:
            data: Raw PDF file bytes.

        Returns:
            The path the PDF was written to.
        """
        self.input_pdf.write_bytes(data)
        return self.input_pdf
