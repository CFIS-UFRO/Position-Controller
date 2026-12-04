"""Asynchronous release checks that keep the Qt event loop responsive."""

from PySide6.QtCore import QCoreApplication, QObject, QThread, Signal, Slot

from src.core.logging import logger
from src.core.releases import UpdateCheckResult, check_for_updates

# --------------------------------------------------------------------------------------------------
# Update checker
# --------------------------------------------------------------------------------------------------
class ReleaseUpdateChecker(QThread):
    """Check for updates on a Qt thread and report the result through signals."""

    succeeded = Signal(UpdateCheckResult)
    failed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        # Destroying a running QThread aborts the process
        QCoreApplication.instance().aboutToQuit.connect(self._wait_for_check)

    def run(self) -> None:
        try:
            check_result = check_for_updates()
        except Exception as exc:
            logger.exception("Could not check for updates")
            self.failed.emit(str(exc))
        else:
            self.succeeded.emit(check_result)

    @Slot()
    def _wait_for_check(self) -> None:
        self.wait()
