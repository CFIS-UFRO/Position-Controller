"""Keyboard controls for broadcasting relative G-code movements."""

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QGridLayout,
    QLabel,
    QSizePolicy,
    QWidget,
)

from src.core.gcode_controller import GCodeController, MovementMode
from src.core.serial_port_monitor import SerialPortMonitor
from src.gui.widgets.help_group_box import HelpGroupBox

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class KeyboardMovementControl(HelpGroupBox):
    """Send configurable relative movements with keyboard keys."""

    MINIMUM_DISTANCE_MM = 0.001
    MAXIMUM_DISTANCE_MM = 100_000.0
    DEFAULT_DISTANCE_MM = 1.0
    MINIMUM_SPEED_MM_S = 0.1
    MAXIMUM_SPEED_MM_S = 1_000.0
    DEFAULT_SPEED_MM_S = 50.0
    _KEY_DIRECTIONS: dict[Qt.Key, tuple[float, float, float]] = {
        Qt.Key.Key_Q: (-1.0, 0.0, 0.0),
        Qt.Key.Key_W: (1.0, 0.0, 0.0),
        Qt.Key.Key_A: (0.0, -1.0, 0.0),
        Qt.Key.Key_S: (0.0, 1.0, 0.0),
        Qt.Key.Key_Z: (0.0, 0.0, -1.0),
        Qt.Key.Key_X: (0.0, 0.0, 1.0),
    }

    def __init__(
        self,
        gcode_controller: GCodeController,
        serial_port_monitor: SerialPortMonitor,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__("keyboard-movement", parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._gcode_controller = gcode_controller
        self._serial_port_monitor = serial_port_monitor
        # Keyboard movement form
        layout = QGridLayout(self.content_group_box)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setHorizontalSpacing(6)
        layout.setVerticalSpacing(8)
        layout.setColumnStretch(2, 1)
        # Activation
        layout.addWidget(QLabel("Keyboard control", self.content_group_box), 0, 0)
        layout.addWidget(QLabel(":", self.content_group_box), 0, 1)
        self._activation_checkbox = QCheckBox("Enabled", self.content_group_box)
        self._activation_checkbox.toggled.connect(self.refresh_serial_connection_state)
        layout.addWidget(self._activation_checkbox, 0, 2)
        # Distance per key press, one row per axis
        self._movement_controls: list[QWidget] = []
        distance_selectors: list[QDoubleSpinBox] = []
        for row_index, mapping in enumerate(
            ("Q = −X    W = +X", "A = −Y    S = +Y", "Z = −Z    X = +Z"),
            start=1,
        ):
            mapping_label = QLabel(mapping, self.content_group_box)
            mapping_label.setStyleSheet("font-weight: 600;")
            selector = self._create_spin_box(
                self.MINIMUM_DISTANCE_MM,
                self.MAXIMUM_DISTANCE_MM,
                self.DEFAULT_DISTANCE_MM,
                " mm",
            )
            layout.addWidget(mapping_label, row_index, 0)
            layout.addWidget(QLabel(":", self.content_group_box), row_index, 1)
            layout.addWidget(selector, row_index, 2)
            self._movement_controls.extend((mapping_label, selector))
            distance_selectors.append(selector)
        self._distance_selectors = tuple(distance_selectors)
        # Movement speed
        speed_label = QLabel("Speed", self.content_group_box)
        layout.addWidget(speed_label, 4, 0)
        layout.addWidget(QLabel(":", self.content_group_box), 4, 1)
        self._speed_selector = self._create_spin_box(
            self.MINIMUM_SPEED_MM_S,
            self.MAXIMUM_SPEED_MM_S,
            self.DEFAULT_SPEED_MM_S,
            " mm/s",
        )
        layout.addWidget(self._speed_selector, 4, 2)
        self._movement_controls.extend((speed_label, self._speed_selector))
        # Movement keys: window shortcuts fire only while this window is active, text inputs keep
        # the letters typed into them, and a held key moves only once
        self._movement_shortcuts: list[QShortcut] = []
        for key, direction in self._KEY_DIRECTIONS.items():
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
            shortcut.setAutoRepeat(False)
            shortcut.activated.connect(lambda direction=direction: self._move(direction))
            self._movement_shortcuts.append(shortcut)
        self.refresh_serial_connection_state()

    @Slot()
    def refresh_serial_connection_state(self) -> None:
        """Update availability and disarm keyboard control after the last disconnection."""
        has_connection = bool(self._serial_port_monitor.connected_device_ports)
        if not has_connection:
            self._activation_checkbox.setChecked(False)
        self._activation_checkbox.setEnabled(has_connection)
        is_armed = has_connection and self._activation_checkbox.isChecked()
        for control in self._movement_controls:
            control.setEnabled(is_armed)
        for shortcut in self._movement_shortcuts:
            shortcut.setEnabled(is_armed)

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

    def _move(self, direction: tuple[float, float, float]) -> None:
        x, y, z = (
            axis_direction * selector.value()
            for axis_direction, selector in zip(direction, self._distance_selectors, strict=True)
        )
        self._gcode_controller.move(MovementMode.RELATIVE, x, y, z, self._speed_selector.value())
