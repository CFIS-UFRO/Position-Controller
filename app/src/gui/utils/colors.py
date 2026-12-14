"""Application colors and color-scheme detection."""

from dataclasses import dataclass
from enum import StrEnum

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

# --------------------------------------------------------------------------------------------------
# Color scheme
# --------------------------------------------------------------------------------------------------
def is_dark_mode() -> bool:
    """Returns whether the application uses a dark color scheme."""
    return QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark

# --------------------------------------------------------------------------------------------------
# Accent colors
# --------------------------------------------------------------------------------------------------
class AccentColor(StrEnum):
    """Status and highlight colors that read on both light and dark themes."""

    BLUE = "#2563c9"
    GRAY = "#6f7378"
    GREEN = "#1f8f4d"
    RED = "#b43a35"


# Text drawn on an accent-colored background
ACCENT_TEXT_COLOR = "#ffffff"

# --------------------------------------------------------------------------------------------------
# Faint colors
# --------------------------------------------------------------------------------------------------
FAINT_TEXT_WEIGHT = 0.55  # Share of the text color in faint text on the window background
FAINT_ACCENT_TEXT_ALPHA = 150  # Opacity of faint text on an accent-colored background
ACCENT_DIVIDER_ALPHA = 110  # Opacity of dividers on an accent-colored background


def get_faint_text_color(palette: QPalette) -> QColor:
    """Return the text color mixed into the window background, for secondary text.

    Mixing instead of using a fixed gray keeps it readable on light and dark themes.
    """
    text_rgb = palette.color(QPalette.ColorRole.WindowText).getRgb()[:3]
    background_rgb = palette.color(QPalette.ColorRole.Window).getRgb()[:3]
    return QColor(
        *(
            round(text * FAINT_TEXT_WEIGHT + background * (1 - FAINT_TEXT_WEIGHT))
            for text, background in zip(text_rgb, background_rgb)
        )
    )


def with_alpha(color: str, alpha: int) -> QColor:
    """Return a color with the given opacity, from 0 (transparent) to 255 (opaque)."""
    result = QColor(color)
    result.setAlpha(alpha)
    return result

# --------------------------------------------------------------------------------------------------
# Terminal colors
# --------------------------------------------------------------------------------------------------
class TerminalColor(StrEnum):
    """Colors of the always-dark serial terminal."""

    BACKGROUND = "#141414"
    SELECTION_BACKGROUND = "#006600"
    SELECTION_TEXT = "#ffffff"
    EVENT = "#40c4ff"
    FAILED = "#ff5252"
    TX = "#b388ff"
    RX = "#00e676"

# --------------------------------------------------------------------------------------------------
# Document colors
# --------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class DocumentColors:
    """Colors of the HTML documents shown in release notes and help manuals."""

    background: str
    text: str
    heading: str
    link: str
    code_background: str
    code_text: str


DARK_DOCUMENT_COLORS = DocumentColors(
    background="#242629",
    text="#f1f3f5",
    heading="#ffffff",
    link="#8ab4f8",
    code_background="#34373b",
    code_text="#f1f3f5",
)
LIGHT_DOCUMENT_COLORS = DocumentColors(
    background="#e6e8eb",
    text="#222222",
    heading="#111111",
    link="#1f5fbf",
    code_background="#d8dde3",
    code_text="#222222",
)


def get_document_colors() -> DocumentColors:
    """Return the document colors for the active color scheme."""
    return DARK_DOCUMENT_COLORS if is_dark_mode() else LIGHT_DOCUMENT_COLORS
