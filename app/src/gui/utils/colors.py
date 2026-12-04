"""Application colors and color-scheme detection."""

from dataclasses import dataclass
from enum import StrEnum

from PySide6.QtCore import Qt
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

    GRAY = "#6f7378"
    GREEN = "#1f8f4d"
    RED = "#b43a35"


# Text drawn on an accent-colored background
ACCENT_TEXT_COLOR = "#ffffff"

# --------------------------------------------------------------------------------------------------
# Terminal colors
# --------------------------------------------------------------------------------------------------
class TerminalColor(StrEnum):
    """Colors of the always-dark serial terminal."""

    BACKGROUND = "#000000"
    TEXT = "#e0e0e0"
    SELECTION_BACKGROUND = "#006600"
    SELECTION_TEXT = "#ffffff"
    EVENT = "#40c4ff"
    FAILED = "#ff5252"
    TX = "#b2ff59"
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
