"""Application title and top-level action buttons."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from src.config import APP_NAME

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class AppHeader(QWidget):
    """Show the application title above the update and help buttons."""

    check_for_updates_requested = Signal()
    help_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        # Title
        title_label = QLabel(APP_NAME)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("font-size: 26px; font-weight: 600;")
        layout.addWidget(title_label)
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(separator)
        # Actions
        actions_layout = QHBoxLayout()
        actions_layout.setSpacing(8)
        actions_layout.addStretch(1)
        updates_button = QPushButton("Check for updates")
        updates_button.clicked.connect(self.check_for_updates_requested)
        actions_layout.addWidget(updates_button)
        help_button = QPushButton("Help")
        help_button.clicked.connect(self.help_requested)
        actions_layout.addWidget(help_button)
        actions_layout.addStretch(1)
        layout.addLayout(actions_layout)
