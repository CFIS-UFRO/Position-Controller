"""Containers with a title header, with or without a contextual help button."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGroupBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from src.gui.utils.help import get_help_manual
from src.gui.widgets.help_button import HelpButton

# --------------------------------------------------------------------------------------------------
# Widgets
# --------------------------------------------------------------------------------------------------
class TitledWidget(QWidget):
    """Display a title, and a help button when given a manual, above a content widget."""

    def __init__(
        self,
        title: str,
        parent: QWidget | None = None,
        *,
        framed: bool = True,
        manual_id: str | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        # Header with the title and help button (always as tall as the button, to align different
        # boxes)
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(8, 0, 8, 0)
        header_layout.setSpacing(6)
        title_label = QLabel(title, self)
        title_label.setStyleSheet("font-size: 12px; font-weight: 600;")
        title_label.setMinimumHeight(HelpButton.BUTTON_SIZE)
        header_layout.addWidget(title_label, alignment=Qt.AlignmentFlag.AlignVCenter)
        if manual_id is not None:
            header_layout.addWidget(
                HelpButton(manual_id, self),
                alignment=Qt.AlignmentFlag.AlignVCenter,
            )
        header_layout.addStretch(1)
        layout.addLayout(header_layout)
        # Content below the header: an untitled group box when framed, a plain widget otherwise
        self.content_widget = QGroupBox(self) if framed else QWidget(self)
        layout.addWidget(self.content_widget, 1)


class HelpWidget(TitledWidget):
    """Display a manual's title and help button above a content widget, framed or not."""

    def __init__(
        self,
        manual_id: str,
        parent: QWidget | None = None,
        *,
        framed: bool = True,
    ) -> None:
        super().__init__(
            get_help_manual(manual_id).title,
            parent,
            framed=framed,
            manual_id=manual_id,
        )
