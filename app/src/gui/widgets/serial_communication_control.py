"""Serial communication controls and connection-status display."""

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFormLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from src.core.logging import logger
from src.core.serial_port_monitor import SerialPortMonitor, format_serial_port
from src.gui.utils.colors import AccentColor
from src.gui.widgets.badge_widget import BadgeWidget
from src.gui.widgets.device_serial_port_selector import DeviceSerialPortSelector
from src.gui.widgets.titled_widget import TitledWidget

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class SerialCommunicationControl(TitledWidget):
    """Open selected serial ports and display their communication status."""

    def __init__(
        self,
        device_selector: DeviceSerialPortSelector,
        serial_port_monitor: SerialPortMonitor,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent, manual_id="serial-communication")
        self._device_selector = device_selector
        self._serial_port_monitor = serial_port_monitor
        self._communication_active = False
        # Status display and communication control
        layout = QVBoxLayout(self.content_widget)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(12)
        # One row per selected port: its name, then its status badge filling the remaining width
        self._status_layout = QFormLayout()
        self._status_layout.setHorizontalSpacing(6)
        self._status_layout.setVerticalSpacing(8)
        self._status_layout.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
        )
        layout.addLayout(self._status_layout)
        self._communication_button = QPushButton("Start", self.content_widget)
        self._communication_button.clicked.connect(self._toggle_communication)
        layout.addWidget(self._communication_button)
        self._refresh_status_display()

    @Slot()
    def handle_device_configuration_changed(self) -> None:
        """Synchronize or refresh communication after device configuration changes."""
        if self._communication_active:
            self._synchronize_connections()
        self._refresh_status_display()

    @Slot()
    def refresh_serial_connection_state(self) -> None:
        """Refresh connection status after a serial connection changes."""
        self._refresh_status_display()

    def _toggle_communication(self) -> None:
        # The button is enabled only while ports are selected or communication is active
        self._communication_active = not self._communication_active
        self._device_selector.set_selection_enabled(not self._communication_active)
        if self._communication_active:
            self._communication_button.setText("Stop")
            self._synchronize_connections()
            logger.info("Serial communication started")
        else:
            self._communication_button.setText("Start")
            self._serial_port_monitor.close_all_connections()
            logger.info("Serial communication stopped")
        self._refresh_status_display()

    def _synchronize_connections(self) -> None:
        self._serial_port_monitor.synchronize_connections(
            self._device_selector.get_selected_device_port_baud_rates()
        )

    def _refresh_status_display(self) -> None:
        # Rebuild the rows; removing a row also deletes its widgets
        while self._status_layout.rowCount():
            self._status_layout.removeRow(0)
        selected_device_ports = [
            device_port
            for device_port in self._device_selector.get_selected_device_ports()
            if device_port is not None
        ]
        self._communication_button.setEnabled(
            self._communication_active or bool(selected_device_ports)
        )
        if not selected_device_ports:
            empty_label = QLabel("No serial ports selected", self.content_widget)
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._status_layout.addRow(empty_label)
            return
        # Ports that are no longer available show their bare device name
        serial_ports = {port.device: port for port in self._serial_port_monitor.serial_ports}
        for device_port in selected_device_ports:
            serial_port = serial_ports.get(device_port)
            label_text = format_serial_port(serial_port) if serial_port is not None else device_port
            status, color, tooltip = self._get_device_status(device_port)
            status_badge = BadgeWidget(status, color, self.content_widget)
            status_badge.setMinimumWidth(100)
            status_badge.setToolTip(tooltip)
            self._status_layout.addRow(QLabel(label_text, self.content_widget), status_badge)

    def _get_device_status(self, device_port: str) -> tuple[str, QColor, str]:
        if not self._communication_active:
            return "Disconnected", AccentColor.GRAY, "Communication has not been started."
        if not self._serial_port_monitor.is_device_available(device_port):
            return "Disconnected", AccentColor.RED, "The selected serial port is not available."
        if self._serial_port_monitor.is_device_connected(device_port):
            return "Connected", AccentColor.GREEN, "The serial port is open and available."
        error = self._serial_port_monitor.get_connection_error(device_port)
        return "Not working", AccentColor.RED, error or "The serial port could not be opened."
