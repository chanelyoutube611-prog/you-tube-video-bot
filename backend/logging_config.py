"""Structured logging configuration for AI Video Studio.

Never logs credentials, API keys, cookies, or private media payloads.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path


def configure_logging(level: str = "INFO", log_dir: Path | None = None) -> logging.Logger:
    """Configure application logger with console output and optional file sink."""
    resolved_level = getattr(logging, level.upper(), logging.INFO)
    logger = logging.getLogger("ai_video_studio")
    logger.setLevel(resolved_level)
    logger.propagate = False

    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_dir / "backend.log", encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


def close_logging_handlers() -> None:
    """Flush and close logger handlers cleanly on shutdown (prevents Windows file locks)."""
    logger = logging.getLogger("ai_video_studio")
    for handler in list(logger.handlers):
        try:
            handler.flush()
            handler.close()
        except OSError:
            pass
        logger.removeHandler(handler)
