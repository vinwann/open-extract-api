"""Structured logging helpers.

Emits ``key=value`` formatted log lines so run/page/stage fields stay greppable
in local development, e.g.::

    run_id=run_abc page=4 stage=docling duration_ms=343 status=completed
"""

import logging
import sys

from src.core.config import get_settings


def configure_logging() -> None:
    """Configure root logging handlers and level from settings."""
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(message)s",
        stream=sys.stdout,
        force=True,
    )


def log_event(logger: logging.Logger, **fields: object) -> None:
    """Log a structured ``key=value`` event line.

    Args:
        logger: Logger to emit the event on.
        **fields: Arbitrary structured fields, e.g. run_id, page_number, stage.
    """
    message = " ".join(f"{key}={value}" for key, value in fields.items())
    logger.info(message)
