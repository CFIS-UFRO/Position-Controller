"""Main application window and top-level actions."""

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QCloseEvent, QCursor, QKeySequence, QShortcut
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
        # Child windows and core services
        self._help_window: HelpWindow | None = None
        self._release_update_window = ReleaseUpdateWindow(self._restart, self)
        self._serial_port_monitor = serial_port_monitor
        self._gcode_controller = gcode_controller
        # Shortcuts
        self._shortcuts: list[QShortcut] = []
        # Window metadata and initial layout
        self.setWindowTitle(APP_NAME)
        self.resize(1_200, 640)
        self._build_content()
        # Application controls
        self._connect_application_signals()
        self._configure_shortcuts()
        QTimer.singleShot(2000, lambda: logger.info(f"Welcome to {APP_NAME}"))

    def _build_content(self) -> None:
        # Central container and layout
        central_widget = QWidget(self)
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(24, 24, 24, 16)
        layout.setSpacing(16)
        # Application title
        title_label = QLabel(APP_NAME, central_widget)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("font-size: 26px; font-weight: 600;")
        layout.addWidget(title_label)
        separator = QFrame(central_widget)
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(separator)
        # Main actions
        actions_layout = QHBoxLayout()
        actions_layout.setContentsMargins(0, 0, 0, 0)
        actions_layout.setSpacing(8)
        actions_layout.addStretch(1)
        updates_button = QPushButton("Check for updates", central_widget)
        updates_button.clicked.connect(self._release_update_window.check_for_updates)
        actions_layout.addWidget(updates_button)
        help_button = QPushButton("Help", central_widget)
        help_button.clicked.connect(self._open_help_window)
        actions_layout.addWidget(help_button)
        actions_layout.addStretch(1)
        layout.addLayout(actions_layout)
        # Main container
        main_container_widget = QWidget(central_widget)
        main_container_layout = QVBoxLayout(main_container_widget)
        main_container_layout.setContentsMargins(0, 0, 0, 0)
        main_container_layout.setSpacing(16)
        controls_widget = QWidget(main_container_widget)
        controls_layout = QHBoxLayout(controls_widget)
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(16)
        left_controls_widget = QWidget(controls_widget)
        left_controls_layout = QVBoxLayout(left_controls_widget)
        left_controls_layout.setContentsMargins(0, 0, 0, 0)
        left_controls_layout.setSpacing(16)
        self._device_serial_port_selector = DeviceSerialPortSelector(
            self._serial_port_monitor,
            left_controls_widget,
        )
        left_controls_layout.addWidget(self._device_serial_port_selector)
        self._serial_communication_control = SerialCommunicationControl(
            self._device_serial_port_selector,
            self._serial_port_monitor,
            left_controls_widget,
        )
        left_controls_layout.addWidget(self._serial_communication_control)
        left_controls_layout.addStretch(1)
        controls_layout.addWidget(left_controls_widget, 1)
        self._movement_control = MovementControl(
            self._gcode_controller,
            self._serial_port_monitor,
            controls_widget,
        )
        controls_layout.addWidget(
            self._movement_control,
            1,
            alignment=Qt.AlignmentFlag.AlignTop,
        )
        right_controls_widget = QWidget(controls_widget)
        right_controls_layout = QVBoxLayout(right_controls_widget)
        right_controls_layout.setContentsMargins(0, 0, 0, 0)
        right_controls_layout.setSpacing(16)
        self._keyboard_movement_control = KeyboardMovementControl(
            self._gcode_controller,
            self._serial_port_monitor,
            right_controls_widget,
        )
        right_controls_layout.addWidget(self._keyboard_movement_control)
        self._custom_message_control = CustomMessageControl(
            self._serial_port_monitor,
            right_controls_widget,
        )
        right_controls_layout.addWidget(self._custom_message_control)
        right_controls_layout.addStretch(1)
        controls_layout.addWidget(right_controls_widget, 1)
        content_splitter = QSplitter(
            Qt.Orientation.Vertical,
            main_container_widget,
        )
        content_splitter.setChildrenCollapsible(False)
        content_splitter.setHandleWidth(8)
        content_splitter.addWidget(controls_widget)
        self._terminal_widget = TerminalWidget(content_splitter)
        content_splitter.addWidget(self._terminal_widget)
        content_splitter.setStretchFactor(0, 1)
        content_splitter.setStretchFactor(1, 0)
        content_splitter.setSizes([1_000, TerminalWidget.INITIAL_HEIGHT])
        main_container_layout.addWidget(content_splitter)
        layout.addWidget(main_container_widget, 1)
        # Version footer
        version_label = QLabel(f"Version {get_current_version()}", central_widget)
        version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        version_label.setStyleSheet("font-size: 13px;")
        layout.addWidget(version_label)

    def _connect_application_signals(self) -> None:
        self._serial_port_monitor_signals = SerialPortMonitorSignals(
            self._serial_port_monitor,
            self,
        )
        # Serial-port availability and device configuration
        self._serial_port_monitor_signals.serial_ports_changed.connect(
            self._device_serial_port_selector.set_available_serial_ports
        )
        self._device_serial_port_selector.configuration_changed.connect(
            self._serial_communication_control.handle_device_configuration_changed
        )
        # Serial-connection state
        self._serial_port_monitor_signals.serial_connection_changed.connect(
            self._serial_communication_control.handle_serial_connection_changed
        )
        self._serial_port_monitor_signals.serial_connection_changed.connect(
            self._movement_control.handle_serial_connection_changed
        )
        self._serial_port_monitor_signals.serial_connection_changed.connect(
            self._keyboard_movement_control.handle_serial_connection_changed
        )
        self._serial_port_monitor_signals.serial_connection_changed.connect(
            self._custom_message_control.handle_serial_connection_changed
        )
        # Serial-port activity
        self._serial_port_monitor_signals.serial_activity.connect(
            self._terminal_widget.append_serial_activity
        )
        # Read the ports right before subscribing, so later changes arrive as events after these
        for port in self._serial_port_monitor.serial_ports:
            self._terminal_widget.append_serial_activity(
                SerialActivity.PORT_DETECTED, port.device, format_serial_port(port)
            )
        self._serial_port_monitor_signals.connect_to_monitor()

    def _configure_shortcuts(self) -> None:
        """Configure application-level restart and quit shortcuts."""
        for sequence in ("Ctrl+R", "Meta+R"):
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
            shortcut.activated.connect(self._restart)
            self._shortcuts.append(shortcut)
        for sequence in ("Ctrl+Q", "Meta+Q"):
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
            shortcut.activated.connect(self.close)
            self._shortcuts.append(shortcut)

    def center_on_screen(self) -> None:
        """Center the window on the screen containing the mouse cursor."""
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        if screen is None:
            return
        window_frame = self.frameGeometry()
        window_frame.moveCenter(screen.availableGeometry().center())
        self.move(window_frame.topLeft())

    def check_for_updates_on_startup(self) -> None:
        """Check for a new release without showing current-version or error dialogs."""
        self._release_update_window.check_for_updates_on_startup()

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

    def _open_help_window(self) -> None:
        if self._help_window is None:
            self._help_window = HelpWindow(initial_manual_id="getting-started", parent=self)
        self._help_window.show_window()
