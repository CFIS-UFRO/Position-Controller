"""Searchable help-manual navigation and content viewer."""

import re

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtWidgets import (
    QGroupBox,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from src.gui.paths import HELP_DIR
from src.gui.utils.help import get_help_manuals
from src.gui.widgets.html_viewer import HtmlViewer, HtmlViewerStyle

# --------------------------------------------------------------------------------------------------
# Item data roles
# --------------------------------------------------------------------------------------------------
MANUAL_ID_ROLE = Qt.ItemDataRole.UserRole
MANUAL_FILE_ROLE = MANUAL_ID_ROLE + 1
MANUAL_SEARCH_TEXT_ROLE = MANUAL_ID_ROLE + 2

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class HelpManuals(QGroupBox):
    """Search, select, and display indexed HTML help manuals."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        # Splitter with the manual navigation on the left and the viewer on the right
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(0)
        splitter = QSplitter(Qt.Orientation.Horizontal, self)
        layout.addWidget(splitter)
        # Navigation: search input above the manual list
        left_panel = QWidget(splitter)
        left_panel.setMinimumWidth(220)
        left_panel.setMaximumWidth(320)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(4)
        self._search_input = QLineEdit(left_panel)
        self._search_input.setPlaceholderText("Filter manuals...")
        self._search_input.returnPressed.connect(self._apply_search_filter)
        left_layout.addWidget(self._search_input)
        self._manual_list = QListWidget(left_panel)
        self._manual_list.currentItemChanged.connect(self._handle_current_manual_changed)
        left_layout.addWidget(self._manual_list)
        splitter.addWidget(left_panel)
        # Search filter, applied once typing pauses or on Enter
        self._search_timer = QTimer(left_panel)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(300)
        self._search_timer.timeout.connect(self._apply_search_filter)
        self._search_input.textChanged.connect(self._search_timer.start)
        # Viewer that loads manual pages from the help directory and opens web links externally
        self._manual_viewer = HtmlViewer(
            HtmlViewerStyle(include_links=True, include_h1=True, h2_margin="24px 0 8px"),
            splitter,
        )
        self._manual_viewer.setSearchPaths([str(HELP_DIR)])
        self._manual_viewer.setOpenExternalLinks(True)
        splitter.addWidget(self._manual_viewer)
        splitter.setStretchFactor(1, 1)
        # One list entry per indexed manual, with the page text used by the search filter
        self._items_by_id: dict[str, QListWidgetItem] = {}
        for manual in get_help_manuals():
            item = QListWidgetItem(manual.title, self._manual_list)
            self._items_by_id[manual.id] = item
            item.setData(MANUAL_ID_ROLE, manual.id)
            item.setData(MANUAL_FILE_ROLE, manual.file)
            try:
                raw_html = (HELP_DIR / manual.file).read_text(encoding="utf-8")
            except OSError:
                content_text = ""
            else:
                content_text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", raw_html)).strip()
            # Lowercase title and content once so filtering is a single substring check
            item.setData(MANUAL_SEARCH_TEXT_ROLE, f"{manual.title} {content_text}".lower())
        # Show the first manual by default
        self._manual_list.setCurrentRow(0)

    def open_manual(self, manual_id: str) -> None:
        """Select a help manual by identifier, clearing the selection when it is not indexed."""
        self._manual_list.setCurrentItem(self._items_by_id.get(manual_id))

    def get_current_manual_log_entry(self) -> str:
        """Return a human-readable description of the selected manual."""
        current_item = self._manual_list.currentItem()
        if current_item is None:
            return "none"
        return f"{current_item.text()} ({current_item.data(MANUAL_ID_ROLE)})"

    def _apply_search_filter(self) -> None:
        self._search_timer.stop()
        search_text = self._search_input.text().lower()
        for index in range(self._manual_list.count()):
            item = self._manual_list.item(index)
            item.setHidden(search_text not in item.data(MANUAL_SEARCH_TEXT_ROLE))

    def _handle_current_manual_changed(
        self,
        current: QListWidgetItem | None,
        _previous: QListWidgetItem | None,
    ) -> None:
        if current is None:
            self._manual_viewer.clear()
            return
        self._manual_viewer.setSource(QUrl(current.data(MANUAL_FILE_ROLE)))
