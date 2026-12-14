"""Reusable badge label and progress widgets."""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPaintEvent
from PySide6.QtWidgets import QLabel, QProgressBar, QWidget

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


class ProgressBadgeWidget(QProgressBar):
    """Display a progress bar shaped like a badge: a gray track filled with an accent color and
    the progress text centered on top."""

    HEIGHT = 24

    def __init__(self, color: AccentColor, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(self.HEIGHT)
        self._color = color
        self._font = QFont(self.font())
        self._font.setPixelSize(12)
        self._font.setWeight(QFont.Weight.DemiBold)

    def set_color(self, color: AccentColor) -> None:
        """Set the fill color."""
        self._color = color
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = QPainterPath()
        track.addRoundedRect(QRectF(self.rect()), self.HEIGHT / 2, self.HEIGHT / 2)
        painter.fillPath(track, QColor(AccentColor.GRAY))
        # Clipped to the track, so even a thin fill keeps the rounded left end
        span = self.maximum() - self.minimum()
        fraction = (self.value() - self.minimum()) / span if span > 0 else 0.0
        painter.setClipPath(track)
        painter.fillRect(QRectF(0, 0, self.width() * fraction, self.height()), QColor(self._color))
        painter.setClipping(False)
        painter.setFont(self._font)
        painter.setPen(QColor(ACCENT_TEXT_COLOR))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.text())
