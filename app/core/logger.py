"""Logging setup: daily file under logs/ plus optional UI callback handler."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Callable

from app.core import paths

LOG_NAME = "app"
_callback_handler: "CallbackHandler | None" = None


class CallbackHandler(logging.Handler):
    """Forward formatted log records to a UI callback (e.g. log page)."""

    def __init__(self, callback: Callable[[str], None]) -> None:
        super().__init__()
        self._callback = callback

    def emit(self, record: logging.LogRecord) -> None:
        try:
            message = self.format(record)
            self._callback(message)
        except Exception:
            self.handleError(record)


def _log_file_path() -> Path:
    return paths.logs_dir() / f"app-{datetime.now().strftime('%Y%m%d')}.log"


def setup_logger(
    level: int = logging.INFO,
    callback: Callable[[str], None] | None = None,
) -> logging.Logger:
    """Configure the app logger.

    Writes to ``logs/app-YYYYMMDD.log`` and optionally attaches a callback
    handler so the UI log page can mirror lines live.
    """
    global _callback_handler

    paths.ensure_dirs()
    logger = logging.getLogger(LOG_NAME)
    logger.setLevel(level)
    logger.propagate = False

    # Idempotent: drop previous handlers we installed.
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    _callback_handler = None

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(_log_file_path(), encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.setLevel(level)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    stream_handler.setLevel(level)
    logger.addHandler(stream_handler)

    if callback is not None:
        _callback_handler = CallbackHandler(callback)
        _callback_handler.setFormatter(formatter)
        _callback_handler.setLevel(level)
        logger.addHandler(_callback_handler)

    return logger
