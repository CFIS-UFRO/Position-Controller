"""Reusable badge label widget."""

from enum import StrEnum

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget


# --------------------------------------------------------------------------------------------------
# Colors
# --------------------------------------------------------------------------------------------------
class BadgeColor(StrEnum):
    """Background colors supported by the badge."""

    GRAY = "#6f7378"
    GREEN = "#1f8f4d"
    ORANGE = "#c46a1a"
    RED = "#b43a35"


# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class BadgeWidget(QLabel):
    """Display centered text on a rounded, colored background."""

    def __init__(
        self,
        text: str,
        color: BadgeColor,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(24)
        self.set_color(color)

    def set_color(self, color: BadgeColor) -> None:
        """Set the badge background color."""
        self.setStyleSheet(
            f"""
            background-color: {color};
            border-radius: 12px;
            color: white;
            font-size: 12px;
            font-weight: 600;
            padding: 0 12px;
            """
        )
