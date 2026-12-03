"""Application version footer."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget

from src.core.releases import get_current_version

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class VersionFooter(QLabel):
    """Show the running application version, centered."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(f"Version {get_current_version()}", parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("font-size: 13px;")
