"""Controls for sending custom messages over active serial connections."""

from PySide6.QtCore import Slot
from PySide6.QtWidgets import (
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.core.gcode_controller import GCodeController
from src.core.serial_port_monitor import SerialPortMonitor
from src.gui.widgets.titled_widget import TitledWidget

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class CustomMessageControl(TitledWidget):
    """Broadcast user-entered messages to all open serial ports."""

    def __init__(
        self,
        gcode_controller: GCodeController,
        serial_port_monitor: SerialPortMonitor,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent, manual_id="custom-message")
        self._gcode_controller = gcode_controller
        self._serial_port_monitor = serial_port_monitor
        # Message input and send action
        layout = QVBoxLayout(self.content_widget)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)
        self._message_input = QLineEdit(self.content_widget)
        self._message_input.setPlaceholderText("Enter a message")
        self._message_input.textChanged.connect(self._update_send_button)
        self._message_input.returnPressed.connect(self._send_message)
        layout.addWidget(self._message_input)
        self._send_button = QPushButton("Send", self.content_widget)
        self._send_button.clicked.connect(self._send_message)
        layout.addWidget(self._send_button)
        self._update_send_button()

    @Slot()
    def refresh_serial_connection_state(self) -> None:
        """Update message availability after a serial connection changes."""
        self._update_send_button()

    def _can_send(self) -> bool:
        return bool(
            self._message_input.text().strip()
            and self._serial_port_monitor.connected_device_ports
        )

    @Slot()
    def _send_message(self) -> None:
        if not self._can_send():
            return
        if self._serial_port_monitor.broadcast_write(f"{self._message_input.text()}\n".encode()):
            # The message may move the devices, so the commanded position is no longer known
            self._gcode_controller.forget_last_commanded_position()
            self._message_input.clear()

    @Slot()
    def _update_send_button(self) -> None:
        self._send_button.setEnabled(self._can_send())
