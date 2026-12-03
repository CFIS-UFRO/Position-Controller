"""Main application window and top-level actions."""

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QMainWindow, QSplitter, QVBoxLayout, QWidget

from src.config import APP_NAME, RESTART_EXIT_CODE
from src.core.gcode_controller import GCodeController
from src.core.logging import logger
from src.core.serial_port_monitor import SerialActivity, SerialPortMonitor, format_serial_port
from src.gui.widgets.app_header import AppHeader
from src.gui.widgets.device_controls_panel import DeviceControlsPanel
from src.gui.widgets.terminal_widget import TerminalWidget
from src.gui.widgets.version_footer import VersionFooter
from src.gui.windows.help_window import HelpWindow
from src.gui.windows.release_update_window import ReleaseUpdateWindow

# --------------------------------------------------------------------------------------------------
# Main window
# --------------------------------------------------------------------------------------------------
class MainWindow(QMainWindow):
    """Main application window and reusable application shell."""

    # The monitor calls back from its worker thread; Qt queues these signals to the GUI thread
    _serial_ports_changed = Signal(list)
    _serial_connection_changed = Signal(str, bool, int)
    _serial_activity = Signal(object, str, str)  # (SerialActivity, device_port, text)

    def __init__(
        self,
        serial_port_monitor: SerialPortMonitor,
        gcode_controller: GCodeController,
    ) -> None:
        super().__init__()
        # Child windows
        self._help_window = HelpWindow(initial_manual_id="getting-started", parent=self)
        self._release_update_window = ReleaseUpdateWindow(self._restart, self)
        # Window metadata, content and controls
        self.setWindowTitle(APP_NAME)
        self._build_content(serial_port_monitor, gcode_controller)
        self._connect_serial_port_monitor(serial_port_monitor)
        self._configure_shortcuts()
        # Check for updates once the event loop starts
        QTimer.singleShot(0, self._release_update_window.check_for_updates_on_startup)

    def _build_content(
        self,
        serial_port_monitor: SerialPortMonitor,
        gcode_controller: GCodeController,
    ) -> None:
        # Header with the top-level actions
        header = AppHeader()
        header.check_for_updates_requested.connect(self._release_update_window.check_for_updates)
        header.help_requested.connect(self._help_window.show_window)
        # Device controls on top, terminal below
        self._device_controls_panel = DeviceControlsPanel(serial_port_monitor, gcode_controller)
        self._terminal_widget = TerminalWidget()
        content_splitter = QSplitter(Qt.Orientation.Vertical)
        content_splitter.setChildrenCollapsible(False)
        content_splitter.setHandleWidth(8)
        content_splitter.addWidget(self._device_controls_panel)
        content_splitter.addWidget(self._terminal_widget)
        content_splitter.setStretchFactor(0, 1)
        content_splitter.setSizes([1_000, TerminalWidget.INITIAL_HEIGHT])
        # Central layout
        central_widget = QWidget()
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(24, 24, 24, 16)
        layout.setSpacing(16)
        layout.addWidget(header)
        layout.addWidget(content_splitter, 1)
        layout.addWidget(VersionFooter())
        self.setCentralWidget(central_widget)

    def _connect_serial_port_monitor(self, serial_port_monitor: SerialPortMonitor) -> None:
        """Show the current ports, then forward later monitor events to the widgets."""
        # Connect the signals before subscribing, or events emitted in between are lost
        self._serial_ports_changed.connect(self._device_controls_panel.set_available_serial_ports)
        self._serial_connection_changed.connect(
            self._device_controls_panel.handle_serial_connection_changed
        )
        self._serial_activity.connect(self._terminal_widget.append_serial_activity)
        # Read the ports right before subscribing, so later changes arrive as events after these
        for port in serial_port_monitor.serial_ports:
            self._terminal_widget.append_serial_activity(
                SerialActivity.PORT_DETECTED, port.device, format_serial_port(port)
            )
        self._serial_port_monitor = serial_port_monitor
        serial_port_monitor.on_serial_ports_changed = self._serial_ports_changed.emit
        serial_port_monitor.on_serial_connection_changed = self._serial_connection_changed.emit
        serial_port_monitor.on_serial_activity = self._serial_activity.emit

    def _configure_shortcuts(self) -> None:
        """Configure application-level restart and quit shortcuts."""
        # Parented to the window, so Qt keeps the shortcuts alive
        shortcut_actions = (
            (("Ctrl+R", "Meta+R"), self._restart),
            (("Ctrl+Q", "Meta+Q"), self.close),
        )
        for sequences, action in shortcut_actions:
            for sequence in sequences:
                shortcut = QShortcut(QKeySequence(sequence), self)
                shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
                shortcut.activated.connect(action)

    def disconnect_core_events(self) -> None:
        """Stop forwarding core events to this window's widgets."""
        self._serial_port_monitor.on_serial_ports_changed = None
        self._serial_port_monitor.on_serial_connection_changed = None
        self._serial_port_monitor.on_serial_activity = None

    def closeEvent(self, event: QCloseEvent) -> None:
        """Log the quit; closing the last main window ends the event loop with exit code 0."""
        logger.info("Quit requested")
        super().closeEvent(event)

    def _restart(self) -> None:
        """End the event loop with the exit code that makes the launcher start the app again."""
        logger.info("Restart requested")
        QApplication.exit(RESTART_EXIT_CODE)

