"""Theme-aware HTML viewer used for release notes and help manuals."""

from PySide6.QtWidgets import QTextBrowser, QWidget

from src.gui.utils.colors import DocumentColor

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
        background = DocumentColor.BACKGROUND.name()
        text = DocumentColor.TEXT.name()
        self.setStyleSheet(
            f"QTextBrowser {{ background-color: {background}; color: {text}; }}"
        )
        self.document().setDefaultStyleSheet(
            f"""
            html, body {{
                background-color: {background};
                color: {text};
                margin: 20px;
                line-height: 1.5;
            }}
            h1, h2, h3 {{ color: {DocumentColor.HEADING.name()}; }}
            h1 {{ font-size: 24px; margin: 0 0 16px; }}
            h2 {{ font-size: 18px; margin: 24px 0 8px; }}
            p, li {{ font-size: 14px; }}
            a {{ color: {DocumentColor.LINK.name()}; }}
            code {{
                background-color: {DocumentColor.CODE_BACKGROUND.name()};
                color: {DocumentColor.CODE_TEXT.name()};
                padding: 2px 4px;
            }}
            """
        )
