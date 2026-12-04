"""Release update dialog and installation action."""

from collections.abc import Callable

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.config import APP_NAME
from src.core.logging import logger
from src.core.paths import PROJECT_DIR
from src.core.releases import UpdateCheckResult, install_update
from src.gui.utils.release_update_checker import ReleaseUpdateChecker
from src.gui.utils.windows import bring_to_front
from src.gui.widgets.release_update_details import ReleaseUpdateDetails

# --------------------------------------------------------------------------------------------------
# Dialog
# --------------------------------------------------------------------------------------------------
class ReleaseUpdateWindow(QDialog):
    """Display the latest release and install it when appropriate."""

    def __init__(
        self,
        restart_callback: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        # Update state
        self._check_result: UpdateCheckResult | None = None
        self._restart_callback = restart_callback
        self._updates_disabled_by_git = (PROJECT_DIR / ".git").exists()
        self._silent_check = False
        self._details: ReleaseUpdateDetails | None = None
        # Background release checker
        self._update_checker = ReleaseUpdateChecker(self)
        self._update_checker.succeeded.connect(self._handle_check_success)
        self._update_checker.failed.connect(self._handle_check_failure)
        # Dialog metadata and content
        self.setWindowTitle("Updates")
        self.resize(700, 500)
        self._build_content()

    def _build_content(self) -> None:
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(16, 16, 16, 16)
        self._layout.setSpacing(12)
        # Release status content
        self._status_label = QLabel("Obtaining release information...", self)
        self._status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_label.setWordWrap(True)
        self._layout.addWidget(self._status_label, 1)
        # Dialog actions
        actions_layout = QHBoxLayout()
        actions_layout.addStretch(1)
        self._update_button = QPushButton("Install update", self)
        self._update_button.setEnabled(False)
        self._update_button.clicked.connect(self._handle_update_clicked)
        actions_layout.addWidget(self._update_button, 0, Qt.AlignmentFlag.AlignCenter)
        self._close_button = QPushButton("Close", self)
        self._close_button.setDefault(True)
        self._close_button.clicked.connect(self.accept)
        actions_layout.addWidget(self._close_button, 0, Qt.AlignmentFlag.AlignCenter)
        actions_layout.addStretch(1)
        self._layout.addLayout(actions_layout)
        # Development-checkout warning
        if self._updates_disabled_by_git:
            git_warning_label = QLabel(
                "Git repository detected.\n"
                "In-app updates are disabled.\n"
                "Run 'git pull' from the project directory to download and apply the latest changes.",
                self,
            )
            git_warning_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            git_warning_label.setWordWrap(True)
            git_warning_label.setStyleSheet("font-weight: 600;")
            self._layout.addWidget(git_warning_label)

    # Update check
    def check_for_updates(self) -> None:
        """Check for releases and show progress and results."""
        self._start_update_check(silent=False)

    def check_for_updates_on_startup(self) -> None:
        """Check for a new release without showing current-version or error states."""
        self._start_update_check(silent=True)

    def _start_update_check(self, silent: bool) -> None:
        # Manual checks open the window right away; silent checks only open it for a new release.
        if self._update_checker.isRunning():
            # A manual request during a silent check turns it into a manual one.
            self._silent_check = self._silent_check and silent
        else:
            self._silent_check = silent
            self._show_status_state("Obtaining release information...")
            self._update_checker.start()
        if not silent:
            bring_to_front(self)

    @Slot(UpdateCheckResult)
    def _handle_check_success(self, check_result: UpdateCheckResult) -> None:
        self._show_release_details(check_result)
        if (
            self._silent_check
            and check_result.is_update_available
            and not self._updates_disabled_by_git
        ):
            bring_to_front(self)

    @Slot(str)
    def _handle_check_failure(self, error_message: str) -> None:
        self._show_status_state("Could not obtain release information.")
        if not self._silent_check and self.isVisible():
            QMessageBox.warning(self, "Updates unavailable", error_message)

    # Content states
    def _show_status_state(self, message: str) -> None:
        self._check_result = None
        if self._details is not None:
            self._details.setParent(None)
            self._details.deleteLater()
            self._details = None
        self._status_label.setText(message)
        self._status_label.show()
        self._update_button.setEnabled(False)
        self._close_button.setDefault(True)

    def _show_release_details(self, check_result: UpdateCheckResult) -> None:
        self._check_result = check_result
        self._status_label.hide()
        self._details = ReleaseUpdateDetails(check_result, self)
        self._layout.insertWidget(0, self._details, 1)
        can_install = check_result.is_update_available and not self._updates_disabled_by_git
        self._update_button.setEnabled(can_install)
        self._close_button.setDefault(not can_install)

    # Installation
    def _handle_update_clicked(self) -> None:
        # Keep a local reference: processEvents below may start a new check that clears _check_result.
        check_result = self._check_result
        if check_result is None:
            return
        answer = QMessageBox.question(
            self,
            "Install update",
            f"Install {APP_NAME} {check_result.latest_version} and restart the application?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._update_button.setEnabled(False)
        self._update_button.setText("Updating...")
        QApplication.processEvents()
        try:
            install_update(check_result)
        except Exception as exc:
            logger.exception("Update installation failed")
            self._update_button.setText("Install update")
            self._update_button.setEnabled(self._check_result is check_result)
            QMessageBox.warning(self, "Update failed", str(exc))
            return
        self._restart_callback()
