"""Simple, local-only logging.

Logs are written to a rotating text file under the config directory. Nothing is sent
over the network. A GUI handler can be attached so the Logs tab shows live output.
"""

from __future__ import annotations

import logging
import logging.handlers
import sys
from pathlib import Path

from . import config

_LOGGER_NAME = "steam_folder_helper"
_file_handler: logging.handlers.RotatingFileHandler | None = None
_gui_handlers: list[logging.Handler] = []


class GuiHandler(logging.Handler):
    """Push records to a callback so the GUI can render them live."""

    def __init__(self, callback) -> None:
        super().__init__()
        self._callback = callback

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._callback(self.format(record), record)
        except Exception:
            self.handleError(record)


def get_logger() -> logging.Logger:
    logger = logging.getLogger(_LOGGER_NAME)
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")

    try:
        log_dir = config.get_config_dir() / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        fh = logging.handlers.RotatingFileHandler(
            log_dir / "app.log", maxBytes=512_000, backupCount=3, encoding="utf-8"
        )
        fh.setFormatter(fmt)
        fh.setLevel(logging.DEBUG)
        logger.addHandler(fh)
        globals()["_file_handler"] = fh
    except OSError:
        # If we cannot write a log file, at least keep a stderr handler.
        sh = logging.StreamHandler(sys.stderr)
        sh.setFormatter(fmt)
        logger.addHandler(sh)

    return logger


def set_level(level: str) -> None:
    """Adjust the file handler level from a settings value (e.g. INFO, DEBUG)."""
    logger = get_logger()
    lvl = getattr(logging, str(level).upper(), logging.INFO)
    for h in logger.handlers:
        if isinstance(h, logging.handlers.RotatingFileHandler):
            h.setLevel(lvl)


def add_gui_handler(callback) -> GuiHandler:
    logger = get_logger()
    handler = GuiHandler(callback)
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%H:%M:%S"))
    handler.setLevel(logging.DEBUG)
    logger.addHandler(handler)
    _gui_handlers.append(handler)
    return handler


def remove_gui_handler(handler: logging.Handler) -> None:
    logger = get_logger()
    if handler in logger.handlers:
        logger.removeHandler(handler)
    if handler in _gui_handlers:
        _gui_handlers.remove(handler)
