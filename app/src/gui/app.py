"""Graphical user interface startup and lifecycle."""

import sys

from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from src.core.config import APP_NAME, ORGANIZATION_NAME, RESTART_EXIT_CODE
from src.core.logging import logger
from src.core.services import Services
from src.gui.paths import get_icon_file_path
from src.gui.utils.qt_log_handler import install_qt_log_handler
from src.gui.windows.main_window import MainWindow

# --------------------------------------------------------------------------------------------------
# Application lifecycle
# --------------------------------------------------------------------------------------------------
def restart_app(app: QApplication) -> None:
    """Request a launcher-level application restart."""
    logger.info("Restart requested")
    app.exit(RESTART_EXIT_CODE)
# --------------------------------------------------------------------------------------------------
def quit_app(app: QApplication) -> None:
    """Quit the current application process."""
    logger.info("Quit requested")
    app.quit()
# --------------------------------------------------------------------------------------------------
def about_to_quit(window: MainWindow) -> None:
    """Close serial communication while widgets exist and detach them from the core services."""
    window.stop_serial_communication()
    window.disconnect_core_events()
# --------------------------------------------------------------------------------------------------
def run_gui(services: Services) -> int:
    """Create the Qt application, run its event loop, and own the core services lifecycle."""
    install_qt_log_handler()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(ORGANIZATION_NAME)
    app.setWindowIcon(QIcon(str(get_icon_file_path())))
    window = MainWindow(
        services,
        restart_callback=lambda: restart_app(app),
        quit_callback=lambda: quit_app(app),
    )
    app.aboutToQuit.connect(lambda: about_to_quit(window))
    services.start()
    try:
        window.showMaximized()
        QTimer.singleShot(0, window.check_for_updates_on_startup)
        return app.exec()
    finally:
        services.shutdown()
