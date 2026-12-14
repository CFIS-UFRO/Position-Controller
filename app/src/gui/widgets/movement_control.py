"""Positioning controls for broadcasting G-code movements."""

from PySide6.QtCore import Slot
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from src.core.gcode_controller import GCodeController, MovementMode
from src.core.serial_port_monitor import SerialPortMonitor
from src.gui.utils.spin_boxes import create_coordinate_spin_box, create_speed_spin_box
from src.gui.widgets.titled_widget import TitledWidget

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class MovementControl(TitledWidget):
    """Configure and send positioning commands to all open serial ports."""

    _AXES = ("X", "Y", "Z")

    def __init__(
        self,
        gcode_controller: GCodeController,
        serial_port_monitor: SerialPortMonitor,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent, manual_id="movement-control")
        self._gcode_controller = gcode_controller
        self._serial_port_monitor = serial_port_monitor
        # Movement form with labels in the first column, separators aligned in the second and
        # inputs in the third
        layout = QGridLayout(self.content_widget)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setHorizontalSpacing(6)
        layout.setVerticalSpacing(8)
        layout.setColumnStretch(2, 1)
        # Origin commands, one full-width button each
        origin_commands = (
            ("Set current position as origin", gcode_controller.set_current_position_as_origin),
            ("Go to home and set as origin", gcode_controller.go_to_home_and_set_as_origin),
            ("Go to origin", self._go_to_origin),
        )
        for row, (text, command) in enumerate(origin_commands):
            button = QPushButton(text, self.content_widget)
            button.clicked.connect(command)
            layout.addWidget(button, row, 0, 1, 3)
        # Movement type, target coordinates and speed
        self._movement_type_selector = QComboBox(self.content_widget)
        self._movement_type_selector.addItem("Relative", MovementMode.RELATIVE)
        self._movement_type_selector.addItem("Absolute", MovementMode.ABSOLUTE)
        self._coordinate_selectors = tuple(
            create_coordinate_spin_box(self.content_widget) for _axis in self._AXES
        )
        self._speed_selector = create_speed_spin_box(self.content_widget)
        form_rows = (
            ("Movement type", self._movement_type_selector),
            *zip(self._AXES, self._coordinate_selectors),
            ("Speed", self._speed_selector),
        )
        for row, (label_text, widget) in enumerate(form_rows, start=len(origin_commands)):
            layout.addWidget(QLabel(label_text, self.content_widget), row, 0)
            layout.addWidget(QLabel(":", self.content_widget), row, 1)
            layout.addWidget(widget, row, 2)
        # Full-width send button below the form
        send_movement_button = QPushButton("Send movement", self.content_widget)
        send_movement_button.clicked.connect(self._send_movement)
        layout.addWidget(send_movement_button, layout.rowCount(), 0, 1, 3)
        self.refresh_serial_connection_state()

    @Slot()
    def refresh_serial_connection_state(self) -> None:
        """Enable the whole form only while a device is connected."""
        self.content_widget.setEnabled(bool(self._serial_port_monitor.connected_device_ports))

    def _go_to_origin(self) -> None:
        self._gcode_controller.go_to_origin(self._speed_selector.value())

    def _send_movement(self) -> None:
        self._gcode_controller.move(
            self._movement_type_selector.currentData(),
            *(selector.value() for selector in self._coordinate_selectors),
            self._speed_selector.value(),
        )
