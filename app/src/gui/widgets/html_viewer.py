"""Theme-aware HTML viewer used for release notes and help manuals."""

from PySide6.QtWidgets import QTextBrowser, QWidget

from src.gui.utils.colors import is_dark_mode

# --------------------------------------------------------------------------------------------------
# Theme colors
# --------------------------------------------------------------------------------------------------
_DARK_COLORS = {
    "background": "#242629",
    "text": "#f1f3f5",
    "heading": "#ffffff",
    "link": "#8ab4f8",
    "code_background": "#34373b",
    "code_text": "#f1f3f5",
}
_LIGHT_COLORS = {
    "background": "#e6e8eb",
    "text": "#222222",
    "heading": "#111111",
    "link": "#1f5fbf",
    "code_background": "#d8dde3",
    "code_text": "#222222",
}

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class HtmlViewer(QTextBrowser):
    """Text browser with application theme-aware document styling."""

    def __init__(
        self,
        h2_margin: str = "0 0 8px",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._apply_theme(h2_margin)

    def _apply_theme(self, h2_margin: str) -> None:
        # Colors follow the color scheme active when the viewer is created
        colors = _DARK_COLORS if is_dark_mode() else _LIGHT_COLORS
        self.setStyleSheet(
            f"QTextBrowser {{ background-color: {colors['background']}; color: {colors['text']}; }}"
        )
        self.document().setDefaultStyleSheet(
            f"""
            html, body {{
                background-color: {colors["background"]};
                color: {colors["text"]};
                margin: 20px;
                line-height: 1.5;
            }}
            h1, h2, h3 {{ color: {colors["heading"]}; }}
            h1 {{ font-size: 24px; margin: 0 0 16px; }}
            h2 {{ font-size: 18px; margin: {h2_margin}; }}
            p, li {{ font-size: 14px; }}
            a {{ color: {colors["link"]}; }}
            code {{
                background-color: {colors["code_background"]};
                color: {colors["code_text"]};
                padding: 2px 4px;
            }}
            """
        )
