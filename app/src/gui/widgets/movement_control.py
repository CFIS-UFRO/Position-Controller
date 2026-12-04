"""Positioning controls for broadcasting G-code movements."""

from PySide6.QtCore import Slot
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QGridLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QWidget,
)

from src.core.gcode_controller import GCodeController, MovementMode
from src.core.serial_port_monitor import SerialPortMonitor
from src.gui.widgets.help_group_box import HelpGroupBox

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class MovementControl(HelpGroupBox):
    """Configure and send positioning commands to all open serial ports."""

    MINIMUM_COORDINATE_MM = -100_000.0
    MAXIMUM_COORDINATE_MM = 100_000.0
    MINIMUM_SPEED_MM_S = 0.1
    MAXIMUM_SPEED_MM_S = 1_000.0
    DEFAULT_SPEED_MM_S = 50.0
    _AXES = ("X", "Y", "Z")

    def __init__(
        self,
        gcode_controller: GCodeController,
        serial_port_monitor: SerialPortMonitor,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__("movement-control", parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._gcode_controller = gcode_controller
        self._serial_port_monitor = serial_port_monitor
        # Movement form with labels in the first column, separators aligned in the second and
        # inputs in the third
        layout = QGridLayout(self.content_group_box)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setHorizontalSpacing(6)
        layout.setVerticalSpacing(8)
        layout.setColumnStretch(2, 1)
        # Origin commands, one full-width button each
        origin_commands = (
            ("Set Current Position as Origin", gcode_controller.set_current_position_as_origin),
            ("Go to Home and Set as Origin", gcode_controller.go_to_home_and_set_as_origin),
            ("Go to Origin", self._go_to_origin),
        )
        origin_buttons = []
        for row, (text, command) in enumerate(origin_commands):
            button = QPushButton(text, self.content_group_box)
            button.clicked.connect(command)
            layout.addWidget(button, row, 0, 1, 3)
            origin_buttons.append(button)
        # Movement type, target coordinates and speed
        self._movement_type_selector = QComboBox(self.content_group_box)
        self._movement_type_selector.addItem("Relative", MovementMode.RELATIVE)
        self._movement_type_selector.addItem("Absolute", MovementMode.ABSOLUTE)
        self._coordinate_selectors = tuple(
            self._create_spin_box(
                self.MINIMUM_COORDINATE_MM,
                self.MAXIMUM_COORDINATE_MM,
                0.0,
                " mm",
            )
            for _axis in self._AXES
        )
        self._speed_selector = self._create_spin_box(
            self.MINIMUM_SPEED_MM_S,
            self.MAXIMUM_SPEED_MM_S,
            self.DEFAULT_SPEED_MM_S,
            " mm/s",
        )
        form_rows = (
            ("Movement type", self._movement_type_selector),
            *zip(self._AXES, self._coordinate_selectors),
            ("Speed", self._speed_selector),
        )
        for row, (label_text, widget) in enumerate(form_rows, start=len(origin_commands)):
            layout.addWidget(QLabel(label_text, self.content_group_box), row, 0)
            layout.addWidget(QLabel(":", self.content_group_box), row, 1)
            layout.addWidget(widget, row, 2)
        # Full-width send button below the form
        send_movement_button = QPushButton("Send Movement", self.content_group_box)
        send_movement_button.clicked.connect(self._send_movement)
        layout.addWidget(send_movement_button, layout.rowCount(), 0, 1, 3)
        # Commands are available only while a device is connected
        self._command_buttons = (*origin_buttons, send_movement_button)
        self.refresh_serial_connection_state()

    @Slot()
    def refresh_serial_connection_state(self) -> None:
        """Update command availability after a serial connection changes."""
        has_connection = bool(self._serial_port_monitor.connected_device_ports)
        for button in self._command_buttons:
            button.setEnabled(has_connection)

    def _create_spin_box(
        self,
        minimum: float,
        maximum: float,
        value: float,
        suffix: str,
    ) -> QDoubleSpinBox:
        spin_box = QDoubleSpinBox(self.content_group_box)
        spin_box.setRange(minimum, maximum)
        spin_box.setDecimals(3)
        spin_box.setSingleStep(1.0)
        spin_box.setSuffix(suffix)
        spin_box.setValue(value)
        return spin_box

    def _go_to_origin(self) -> None:
        self._gcode_controller.go_to_origin(self._speed_selector.value())

    def _send_movement(self) -> None:
        self._gcode_controller.move(
            self._movement_type_selector.currentData(),
            *(selector.value() for selector in self._coordinate_selectors),
            self._speed_selector.value(),
        )
