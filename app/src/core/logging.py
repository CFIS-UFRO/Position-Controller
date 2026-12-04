"""Console and rotating-file logging configuration."""

import logging
import re
import sys
from collections.abc import Sequence
from logging.handlers import RotatingFileHandler
from types import TracebackType
from typing import TextIO

from colorlog import ColoredFormatter

from src.core.paths import LOG_FILE_PATH

# --------------------------------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------------------------------
ANSI_ESCAPE_RE = re.compile(
    r"\x1b(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~]|\][^\x1b]*(?:\x1b\\|\x07))"
)
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

logger = logging.getLogger()
_initialized = False

# --------------------------------------------------------------------------------------------------
# Formatters and handlers
# --------------------------------------------------------------------------------------------------
class _StripAnsiFormatter(logging.Formatter):
    """Format a record after removing ANSI escape sequences."""

    def format(self, record: logging.LogRecord) -> str:
        return ANSI_ESCAPE_RE.sub("", super().format(record))
# --------------------------------------------------------------------------------------------------
class _StreamToLogger:
    """Redirect a text stream to the configured logger."""

    def __init__(self, target_logger: logging.Logger, level: int, original_stream: TextIO | None) -> None:
        self._logger = target_logger
        self._level = level
        self._original_stream = original_stream

    def write(self, message: str) -> None:
        if message.strip():
            self._logger.log(self._level, message.rstrip())

    def flush(self) -> None:
        if self._original_stream is not None:
            self._original_stream.flush()

    def isatty(self) -> bool:
        return self._original_stream.isatty() if self._original_stream is not None else False
# --------------------------------------------------------------------------------------------------
def _log_uncaught_exception(
    exc_type: type[BaseException],
    exc_value: BaseException,
    exc_tb: TracebackType | None,
) -> None:
    """Log uncaught exceptions with their complete traceback."""
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_tb)
        return
    logger.critical("Uncaught exception", exc_info=(exc_type, exc_value, exc_tb))

# --------------------------------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------------------------------
def init_logging() -> None:
    """Configure console, file, stream, warning, and exception logging."""
    global _initialized
    # Skip if already configured to avoid duplicate handlers
    if _initialized:
        return
    # Ensure the log directory exists
    LOG_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    # Let every record reach the handlers, which filter by their own level
    logger.setLevel(logging.DEBUG)
    # Colored console output from INFO upward
    console_handler = logging.StreamHandler(sys.__stdout__)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(
        ColoredFormatter(f"%(log_color)s{LOG_FORMAT}%(reset)s", datefmt=DATE_FORMAT)
    )
    logger.addHandler(console_handler)
    # Rotating file output with every level and no ANSI codes (10 MB x 5 files)
    file_handler = RotatingFileHandler(
        LOG_FILE_PATH,
        maxBytes=10 * 1024 * 1024,
        backupCount=4,
        encoding="utf-8",
    )
    file_handler.setFormatter(_StripAnsiFormatter(LOG_FORMAT, datefmt=DATE_FORMAT))
    logger.addHandler(file_handler)
    # Redirect print and library output to the logger
    sys.stdout = _StreamToLogger(logger, logging.INFO, sys.__stdout__)
    sys.stderr = _StreamToLogger(logger, logging.ERROR, sys.__stderr__)
    # Log uncaught exceptions with their traceback
    sys.excepthook = _log_uncaught_exception
    # Route warnings.warn() messages through the logger
    logging.captureWarnings(True)
    _initialized = True
# --------------------------------------------------------------------------------------------------
def log_tree(items: Sequence[str], header: str | None = None, level: int = logging.INFO) -> None:
    """Log a sequence of items using compact tree branches."""
    if header is not None:
        logger.log(level, header)
    last_index = len(items) - 1
    for index, item in enumerate(items):
        branch = "└──" if index == last_index else "├──"
        logger.log(level, f"{branch} {item}")
