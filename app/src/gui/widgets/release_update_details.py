"""Release status and release-notes widget."""

from PySide6.QtWidgets import QGridLayout, QGroupBox, QLabel, QVBoxLayout, QWidget

from src.core.releases import UpdateCheckResult
from src.gui.utils.colors import AccentColor
from src.gui.utils.release_notes import format_release_entries_html
from src.gui.widgets.html_viewer import HtmlViewer

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class ReleaseUpdateDetails(QGroupBox):
    """Display installed/latest versions and published release notes."""

    def __init__(self, check_result: UpdateCheckResult, parent: QWidget | None = None) -> None:
        super().__init__("Release information", parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        # Update status, highlighted in green when a newer version is available
        status_label = QLabel("You are using the latest version.", self)
        status_style = "font-size: 14px; font-weight: 600;"
        if check_result.is_update_available:
            status_label.setText("A new version is available.")
            status_style += f" color: {AccentColor.GREEN.name()};"
        status_label.setStyleSheet(status_style)
        layout.addWidget(status_label)
        # Installed and latest versions, kept compact on the left
        version_layout = QGridLayout()
        version_layout.setHorizontalSpacing(12)
        version_layout.setVerticalSpacing(6)
        version_layout.setColumnStretch(2, 1)
        for row, (label_text, version) in enumerate(
            (
                ("Current version:", check_result.current_version),
                ("Latest version:", check_result.latest_version),
            )
        ):
            version_layout.addWidget(QLabel(label_text, self), row, 0)
            version_layout.addWidget(QLabel(version, self), row, 1)
        layout.addLayout(version_layout)
        # Release notes, newest first, filling the remaining space
        release_notes = HtmlViewer(self)
        release_notes.setHtml(format_release_entries_html(check_result.releases))
        layout.addWidget(release_notes, 1)
