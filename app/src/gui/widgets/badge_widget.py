"""Reusable badge label and progress widgets, both painted the same way."""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPaintEvent
from PySide6.QtWidgets import QLabel, QProgressBar, QWidget

from src.gui.utils.colors import ACCENT_TEXT_COLOR, AccentColor

# --------------------------------------------------------------------------------------------------
# Badge style
# --------------------------------------------------------------------------------------------------
BADGE_HEIGHT = 24
BADGE_PADDING = 12  # Between the badge ends and its text


def create_badge_font() -> QFont:
    """Return the font of badge texts."""
    font = QFont()
    font.setPixelSize(12)
    font.setWeight(QFont.Weight.DemiBold)
    return font


def _paint_badge(widget: QWidget, text: str, color: AccentColor, fill: float = 1.0) -> None:
    """Paint a rounded gray track filled from the left to ``fill`` with a color, and the text
    centered on top."""
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    track = QPainterPath()
    track.addRoundedRect(QRectF(widget.rect()), BADGE_HEIGHT / 2, BADGE_HEIGHT / 2)
    painter.fillPath(track, QColor(AccentColor.GRAY))
    # Clipped to the track, so even a thin fill keeps the rounded left end
    painter.setClipPath(track)
    painter.fillRect(QRectF(0, 0, widget.width() * fill, widget.height()), QColor(color))
    painter.setClipping(False)
    painter.setFont(widget.font())
    painter.setPen(QColor(ACCENT_TEXT_COLOR))
    painter.drawText(widget.rect(), Qt.AlignmentFlag.AlignCenter, text)

# --------------------------------------------------------------------------------------------------
# Widgets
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
        self.setFixedHeight(BADGE_HEIGHT)
        self.setFont(create_badge_font())
        self.setContentsMargins(BADGE_PADDING, 0, BADGE_PADDING, 0)
        self._color = color

    def set_color(self, color: AccentColor) -> None:
        """Set the badge background color."""
        self._color = color
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        _paint_badge(self, self.text(), self._color)


class ProgressBadgeWidget(QProgressBar):
    """Display a progress bar shaped like a badge: a gray track filled with an accent color and
    the progress text centered on top."""

    def __init__(self, color: AccentColor, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(BADGE_HEIGHT)
        self.setFont(create_badge_font())
        self._color = color

    def set_color(self, color: AccentColor) -> None:
        """Set the fill color."""
        self._color = color
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        span = self.maximum() - self.minimum()
        fill = (self.value() - self.minimum()) / span if span > 0 else 0.0
        _paint_badge(self, self.text(), self._color, fill)
