"""Graphical user interface startup and lifecycle."""

import sys

from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from src.core.config import APP_NAME, ORGANIZATION_NAME, RESTART_EXIT_CODE
from src.core.gcode_controller import GCodeController
from src.core.logging import logger
from src.core.serial_port_monitor import SerialPortMonitor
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
def run_gui(serial_port_monitor: SerialPortMonitor, gcode_controller: GCodeController) -> int:
    """Create the Qt application and run its event loop on top of running core services."""
    install_qt_log_handler()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(ORGANIZATION_NAME)
    app.setWindowIcon(QIcon(str(get_icon_file_path())))
    window = MainWindow(
        serial_port_monitor,
        gcode_controller,
        restart_callback=lambda: restart_app(app),
        quit_callback=lambda: quit_app(app),
    )
    app.aboutToQuit.connect(lambda: about_to_quit(window))
    window.showMaximized()
    QTimer.singleShot(0, window.check_for_updates_on_startup)
    return app.exec()
