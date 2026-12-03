"""Device selection, communication and movement controls laid out in columns."""

from PySide6.QtCore import Slot
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from src.core.gcode_controller import GCodeController
from src.core.serial_port_monitor import SerialPortMonitor
from src.gui.widgets.custom_message_control import CustomMessageControl
from src.gui.widgets.device_serial_port_selector import DeviceSerialPortSelector
from src.gui.widgets.keyboard_movement_control import KeyboardMovementControl
from src.gui.widgets.movement_control import MovementControl
from src.gui.widgets.serial_communication_control import SerialCommunicationControl

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class DeviceControlsPanel(QWidget):
    """Arrange the device controls in three columns and forward serial-port events to them."""

    SPACING = 16

    def __init__(
        self,
        serial_port_monitor: SerialPortMonitor,
        gcode_controller: GCodeController,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        # Controls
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
        # Layout
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(self.SPACING)
        for column_widgets in (
            (self._device_serial_port_selector, self._serial_communication_control),
            (self._movement_control,),
            (self._keyboard_movement_control, self._custom_message_control),
        ):
            layout.addWidget(self._create_column(*column_widgets), 1)

    @Slot(list)
    def set_available_serial_ports(self, serial_ports: list[object]) -> None:
        """Update the serial ports offered by the device selector."""
        self._device_serial_port_selector.set_available_serial_ports(serial_ports)

    @Slot(str, bool, int)
    def handle_serial_connection_changed(
        self,
        device_port: str,
        connected: bool,
        baud_rate: int,
    ) -> None:
        """Update every control that depends on the serial-connection state."""
        for control in (
            self._serial_communication_control,
            self._movement_control,
            self._keyboard_movement_control,
            self._custom_message_control,
        ):
            control.handle_serial_connection_changed(device_port, connected, baud_rate)

    def _create_column(self, *widgets: QWidget) -> QWidget:
        """Stack widgets top-aligned in a borderless column."""
        column = QWidget()
        column_layout = QVBoxLayout(column)
        column_layout.setContentsMargins(0, 0, 0, 0)
        column_layout.setSpacing(self.SPACING)
        for widget in widgets:
            column_layout.addWidget(widget)
        column_layout.addStretch(1)
        return column
