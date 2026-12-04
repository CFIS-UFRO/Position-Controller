"""Reusable badge label widget."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget

from src.gui.utils.colors import ACCENT_TEXT_COLOR, AccentColor

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class BadgeWidget(QLabel):
    """Display centered text on a rounded, colored background."""

    def __init__(
        self,
        text: str,
        color: AccentColor,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(24)
        self.set_color(color)

    def set_color(self, color: AccentColor) -> None:
        """Set the badge background color."""
        self.setStyleSheet(
            f"""
            background-color: {color};
            border-radius: 12px;
            color: {ACCENT_TEXT_COLOR};
            font-size: 12px;
            font-weight: 600;
            padding: 0 12px;
            """
        )
