"""Asynchronous release checks that keep the Qt event loop responsive."""

import threading

from PySide6.QtCore import QObject, Signal

from src.core.logging import logger
from src.core.releases import ReleaseUpdate, get_latest_release_update

# --------------------------------------------------------------------------------------------------
# Update checker
# --------------------------------------------------------------------------------------------------
class ReleaseUpdateChecker(QObject):
    """Resolve the latest release on a background thread and report the result through signals."""

    # Emitted from the background thread; Qt queues them to the receivers' thread.
    succeeded = Signal(ReleaseUpdate)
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
            release_update = get_latest_release_update()
        except Exception as exc:
            logger.exception("Could not check for updates")
            self.is_running = False
            self.failed.emit(str(exc))
        else:
            self.is_running = False
            self.succeeded.emit(release_update)
