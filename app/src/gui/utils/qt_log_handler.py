"""Forward application log records to Qt widgets."""

import logging

from PySide6.QtCore import QObject, Signal

from src.core.logging import logger

# --------------------------------------------------------------------------------------------------
# Handler
# --------------------------------------------------------------------------------------------------
class _QtLogEmitter(QObject):
    """Emit formatted log records through Qt's thread-safe signal delivery."""

    message_logged = Signal(float, str, str)
# --------------------------------------------------------------------------------------------------
class QtLogHandler(logging.Handler):
    """Forward formatted log records to Qt slots."""

    def __init__(self) -> None:
        super().__init__()
        self.emitter = _QtLogEmitter()

    def emit(self, record: logging.LogRecord) -> None:
        try:
            message = self.format(record)
            self.emitter.message_logged.emit(
                record.created,
                record.levelname,
                message,
            )
        except Exception:
            self.handleError(record)

# --------------------------------------------------------------------------------------------------
# Installation
# --------------------------------------------------------------------------------------------------
def install_qt_log_handler() -> None:
    """Attach the shared Qt log handler to the application logger once."""
    if qt_log_handler in logger.handlers:
        return
    qt_log_handler.setLevel(logging.INFO)
    logger.addHandler(qt_log_handler)

# --------------------------------------------------------------------------------------------------
# Shared logging objects
# --------------------------------------------------------------------------------------------------
qt_log_handler = QtLogHandler()
