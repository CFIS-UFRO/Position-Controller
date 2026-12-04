"""Theme-aware HTML viewer used for release notes and help manuals."""

from PySide6.QtWidgets import QTextBrowser, QWidget

from src.gui.utils.colors import get_document_colors

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class HtmlViewer(QTextBrowser):
    """Text browser with application theme-aware document styling."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._apply_theme()

    def _apply_theme(self) -> None:
        # Colors follow the color scheme active when the viewer is created
        colors = get_document_colors()
        self.setStyleSheet(
            f"QTextBrowser {{ background-color: {colors.background}; color: {colors.text}; }}"
        )
        self.document().setDefaultStyleSheet(
            f"""
            html, body {{
                background-color: {colors.background};
                color: {colors.text};
                margin: 20px;
                line-height: 1.5;
            }}
            h1, h2, h3 {{ color: {colors.heading}; }}
            h1 {{ font-size: 24px; margin: 0 0 16px; }}
            h2 {{ font-size: 18px; margin: 24px 0 8px; }}
            p, li {{ font-size: 14px; }}
            a {{ color: {colors.link}; }}
            code {{
                background-color: {colors.code_background};
                color: {colors.code_text};
                padding: 2px 4px;
            }}
            """
        )
