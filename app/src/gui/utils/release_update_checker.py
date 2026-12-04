"""Asynchronous release checks that keep the Qt event loop responsive."""

import threading

from PySide6.QtCore import QObject, Signal

from src.core.logging import logger
from src.core.releases import UpdateCheckResult, check_for_updates

# --------------------------------------------------------------------------------------------------
# Update checker
# --------------------------------------------------------------------------------------------------
class ReleaseUpdateChecker(QObject):
    """Resolve the latest release on a background thread and report the result through signals."""

    # Emitted from the background thread; Qt queues them to the receivers' thread.
    succeeded = Signal(UpdateCheckResult)
    failed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.is_running = False

    def start(self) -> None:
        """Start a release check unless one is already running."""
        if self.is_running:
            return
        self.is_running = True
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        try:
            check_result = check_for_updates()
        except Exception as exc:
            logger.exception("Could not check for updates")
            signal, payload = self.failed, str(exc)
        else:
            signal, payload = self.succeeded, check_result
        self.is_running = False
        signal.emit(payload)
