"""Main application window and top-level actions."""

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from src.config import APP_NAME, RESTART_EXIT_CODE
from src.core.gcode_controller import GCodeController
from src.core.logging import logger
from src.core.releases import get_current_version
from src.core.serial_port_monitor import SerialActivity, SerialPortMonitor, format_serial_port
from src.gui.utils.serial_port_monitor_signals import SerialPortMonitorSignals
from src.gui.widgets.custom_message_control import CustomMessageControl
from src.gui.widgets.device_serial_port_selector import DeviceSerialPortSelector
from src.gui.widgets.keyboard_movement_control import KeyboardMovementControl
from src.gui.widgets.movement_control import MovementControl
from src.gui.widgets.serial_communication_control import SerialCommunicationControl
from src.gui.widgets.terminal_widget import TerminalWidget
from src.gui.windows.help_window import HelpWindow
from src.gui.windows.release_update_window import ReleaseUpdateWindow

# --------------------------------------------------------------------------------------------------
# Main window
# --------------------------------------------------------------------------------------------------
class MainWindow(QMainWindow):
    """Main application window and reusable application shell."""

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
        # Central container and layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(24, 24, 24, 16)
        layout.setSpacing(16)
        # Application title
        title_label = QLabel(APP_NAME)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("font-size: 26px; font-weight: 600;")
        layout.addWidget(title_label)
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(separator)
        # Main actions
        actions_layout = QHBoxLayout()
        actions_layout.setSpacing(8)
        actions_layout.addStretch(1)
        updates_button = QPushButton("Check for updates")
        updates_button.clicked.connect(self._release_update_window.check_for_updates)
        actions_layout.addWidget(updates_button)
        help_button = QPushButton("Help")
        help_button.clicked.connect(self._help_window.show_window)
        actions_layout.addWidget(help_button)
        actions_layout.addStretch(1)
        layout.addLayout(actions_layout)
        # Device controls on top, terminal below
        content_splitter = QSplitter(Qt.Orientation.Vertical)
        content_splitter.setChildrenCollapsible(False)
        content_splitter.setHandleWidth(8)
        controls_widget = QWidget()
        controls_layout = QHBoxLayout(controls_widget)
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(16)
        self._device_serial_port_selector = DeviceSerialPortSelector(serial_port_monitor)
        self._serial_communication_control = SerialCommunicationControl(
            self._device_serial_port_selector,
            serial_port_monitor,
        )
        self._device_serial_port_selector.configuration_changed.connect(
            self._serial_communication_control.handle_device_configuration_changed
        )
        self._movement_control = MovementControl(gcode_controller, serial_port_monitor)
        self._keyboard_movement_control = KeyboardMovementControl(
            gcode_controller,
            serial_port_monitor,
        )
        self._custom_message_control = CustomMessageControl(serial_port_monitor)
        for column_widgets in (
            (self._device_serial_port_selector, self._serial_communication_control),
            (self._movement_control,),
            (self._keyboard_movement_control, self._custom_message_control),
        ):
            controls_layout.addWidget(_create_column(*column_widgets), 1)
        content_splitter.addWidget(controls_widget)
        self._terminal_widget = TerminalWidget()
        content_splitter.addWidget(self._terminal_widget)
        content_splitter.setStretchFactor(0, 1)
        content_splitter.setSizes([1_000, TerminalWidget.INITIAL_HEIGHT])
        layout.addWidget(content_splitter, 1)
        # Version footer
        version_label = QLabel(f"Version {get_current_version()}")
        version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        version_label.setStyleSheet("font-size: 13px;")
        layout.addWidget(version_label)

    def _connect_serial_port_monitor(self, serial_port_monitor: SerialPortMonitor) -> None:
        """Show the current ports, then forward later monitor events to the widgets."""
        self._serial_port_monitor_signals = SerialPortMonitorSignals(serial_port_monitor, self)
        signals = self._serial_port_monitor_signals
        signals.serial_ports_changed.connect(
            self._device_serial_port_selector.set_available_serial_ports
        )
        for control in (
            self._serial_communication_control,
            self._movement_control,
            self._keyboard_movement_control,
            self._custom_message_control,
        ):
            signals.serial_connection_changed.connect(control.handle_serial_connection_changed)
        signals.serial_activity.connect(self._terminal_widget.append_serial_activity)
        # Read the ports right before subscribing, so later changes arrive as events after these
        for port in serial_port_monitor.serial_ports:
            self._terminal_widget.append_serial_activity(
                SerialActivity.PORT_DETECTED, port.device, format_serial_port(port)
            )
        signals.connect_to_monitor()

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
        self._serial_port_monitor_signals.disconnect_from_monitor()

    def closeEvent(self, event: QCloseEvent) -> None:
        """Log the quit; closing the last main window ends the event loop with exit code 0."""
        logger.info("Quit requested")
        super().closeEvent(event)

    def _restart(self) -> None:
        """End the event loop with the exit code that makes the launcher start the app again."""
        logger.info("Restart requested")
        QApplication.exit(RESTART_EXIT_CODE)


# --------------------------------------------------------------------------------------------------
# Layout helpers
# --------------------------------------------------------------------------------------------------
def _create_column(*widgets: QWidget) -> QWidget:
    """Stack widgets top-aligned in a borderless column."""
    column = QWidget()
    column_layout = QVBoxLayout(column)
    column_layout.setContentsMargins(0, 0, 0, 0)
    column_layout.setSpacing(16)
    for widget in widgets:
        column_layout.addWidget(widget)
    column_layout.addStretch(1)
    return column
