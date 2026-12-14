"""Application colors, each ready as a QColor for the active color scheme.

Every color is a class attribute that returns a new QColor, so changing it never affects other
users. Stylesheets and HTML take ``color.name()``, Matplotlib takes ``color.getRgbF()``.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

# --------------------------------------------------------------------------------------------------
# Color scheme
# --------------------------------------------------------------------------------------------------
def is_dark_mode() -> bool:
    """Return whether the application uses a dark color scheme."""
    return QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark


class _Color:
    """A color with an optional dark-scheme variant and an opacity, read as a QColor."""

    def __init__(self, light: str, dark: str | None = None, *, alpha: int = 255) -> None:
        self._light = light
        self._dark = dark
        self._alpha = alpha  # From 0 (transparent) to 255 (opaque)

    def __get__(self, instance: object, owner: type) -> QColor:
        # The color scheme is checked only for colors that change with it
        color = QColor(self._dark if self._dark is not None and is_dark_mode() else self._light)
        color.setAlpha(self._alpha)
        return color

# --------------------------------------------------------------------------------------------------
# Accent colors
# --------------------------------------------------------------------------------------------------
class AccentColor:
    """Status and highlight colors that read on both light and dark color schemes, and the
    colors drawn on top of them."""

    BLUE = _Color("#2563c9")
    GRAY = _Color("#6f7378")
    GREEN = _Color("#1f8f4d")
    RED = _Color("#b43a35")
    # On an accent-colored background
    TEXT = _Color("#ffffff")
    FAINT_TEXT = _Color("#ffffff", alpha=150)
    DIVIDER = _Color("#ffffff", alpha=110)

# --------------------------------------------------------------------------------------------------
# Text colors
# --------------------------------------------------------------------------------------------------
class TextColor:
    """Text colors on the window background."""

    FAINT = _Color("#6c6c6c", "#9a9a9a")  # Secondary text, between the text and the background

# --------------------------------------------------------------------------------------------------
# Box colors
# --------------------------------------------------------------------------------------------------
class BoxColor:
    """Colors of boxes inside a group box, a light shade over its background. Stylesheets take
    ``color.name(QColor.NameFormat.HexArgb)`` to keep the opacity."""

    BACKGROUND = _Color("#000000", "#ffffff", alpha=13)
    BORDER = _Color("#000000", "#ffffff", alpha=26)

# --------------------------------------------------------------------------------------------------
# Document colors
# --------------------------------------------------------------------------------------------------
class DocumentColor:
    """Colors of the HTML documents shown in release notes and help manuals."""

    BACKGROUND = _Color("#e6e8eb", "#242629")
    TEXT = _Color("#222222", "#f1f3f5")
    HEADING = _Color("#111111", "#ffffff")
    LINK = _Color("#1f5fbf", "#8ab4f8")
    CODE_BACKGROUND = _Color("#d8dde3", "#34373b")
    CODE_TEXT = _Color("#222222", "#f1f3f5")

# --------------------------------------------------------------------------------------------------
# Plot colors
# --------------------------------------------------------------------------------------------------
class PlotColor:
    """Colors of the sweep's 3D view."""

    BACKGROUND = _Color("#e6e8eb", "#242629")
    TEXT = _Color("#3a3d40", "#d0d3d6")
    GRID = _Color("#c2c6cb", "#4a4e53")
    PENDING_POINT = _Color("#2563c9", "#669eff")
    VISITED_POINT = _Color("#1a1a1a", "#d9d9d9", alpha=64)

# --------------------------------------------------------------------------------------------------
# Terminal colors
# --------------------------------------------------------------------------------------------------
class TerminalColor:
    """Colors of the always-dark serial terminal."""

    BACKGROUND = _Color("#141414")
    SELECTION_BACKGROUND = _Color("#006600")
    SELECTION_TEXT = _Color("#ffffff")
    EVENT = _Color("#40c4ff")
    FAILED = _Color("#ff5252")
    TX = _Color("#b388ff")
    RX = _Color("#00e676")
