"""Application-level exceptions."""


class ExtractionServiceError(Exception):
    """Base class for all extraction service errors."""


class InvalidUploadError(ExtractionServiceError):
    """Raised when an uploaded file fails validation before streaming starts."""


class RunNotFoundError(ExtractionServiceError):
    """Raised when a requested run id does not exist."""


class PageNotFoundError(ExtractionServiceError):
    """Raised when a requested page does not exist within a run."""


class PageExtractionError(ExtractionServiceError):
    """Raised when a single page fails extraction.

    A page-level failure should not necessarily abort the whole run.
    """

    def __init__(self, code: str, message: str) -> None:
        """Initialize the error with a machine-readable code and a human message.

        Args:
            code: Short machine-readable error code, e.g. "PAGE_EXTRACTION_FAILED".
            message: Human-readable description of the failure.
        """
        super().__init__(message)
        self.code = code
        self.message = message
