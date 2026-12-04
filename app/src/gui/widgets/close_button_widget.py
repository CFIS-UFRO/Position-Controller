"""Reusable centered close button for dialogs."""

from PySide6.QtWidgets import QDialog, QHBoxLayout, QPushButton, QWidget

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class CloseButtonWidget(QWidget):
    """Centered button that accepts its containing dialog."""

    def __init__(self, dialog: QDialog) -> None:
        super().__init__(dialog)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addStretch(1)
        close_button = QPushButton("Close", self)
        close_button.setDefault(True)
        close_button.clicked.connect(dialog.accept)
        layout.addWidget(close_button)
        layout.addStretch(1)
