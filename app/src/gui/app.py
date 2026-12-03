"""Graphical user interface startup and lifecycle."""

import sys

from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from src.config import APP_NAME, ORGANIZATION_NAME
from src.core.gcode_controller import GCodeController
from src.core.serial_port_monitor import SerialPortMonitor
from src.gui.paths import ICON_FILE_PATH
from src.gui.utils.qt_log_handler import install_qt_log_handler
from src.gui.windows.main_window import MainWindow

# --------------------------------------------------------------------------------------------------
# Application lifecycle
# --------------------------------------------------------------------------------------------------
def run_gui(serial_port_monitor: SerialPortMonitor, gcode_controller: GCodeController) -> int:
    """Create the Qt application and run its event loop on top of running core services."""
    install_qt_log_handler()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(ORGANIZATION_NAME)
    app.setWindowIcon(QIcon(str(ICON_FILE_PATH)))
    window = MainWindow(serial_port_monitor, gcode_controller)
    window.showMaximized()
    QTimer.singleShot(0, window.check_for_updates_on_startup)
    try:
        return app.exec()
    finally:
        # The core services outlive the GUI, so stop them from notifying widgets about to be deleted
        window.disconnect_core_events()
