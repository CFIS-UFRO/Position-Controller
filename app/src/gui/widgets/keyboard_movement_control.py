"""Keyboard controls for broadcasting relative G-code movements."""

from PySide6.QtCore import Qt, QTimer, Signal, Slot
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.core.gcode_controller import GCodeController, MovementMode
from src.core.serial_port_monitor import SerialPortMonitor
from src.gui.widgets.badge_widget import BadgeColor
from src.gui.widgets.help_group_box import HelpGroupBox

# --------------------------------------------------------------------------------------------------
# Key cap
# --------------------------------------------------------------------------------------------------
class _KeyCap(QLabel):
    """Keycap for a movement key that emits pressed and lights up green briefly on each press.

    The key is a window shortcut owned by the keycap, so it follows the keycap's enabled state:
    it fires only while the keycap and its ancestors are enabled and this window is active, text
    inputs keep the letters typed into them, and a held key fires only once.
    """

    pressed = Signal()

    WIDTH = 26
    FLASH_DURATION_MS = 100
    _BASE_STYLE = "border-radius: 4px; padding: 1px 0; font-weight: 600;"
    _STYLE = f"{_BASE_STYLE} border: 1px solid palette(mid);"
    _PRESSED_STYLE = (
        f"{_BASE_STYLE} border: 1px solid {BadgeColor.GREEN};"
        f" background-color: {BadgeColor.GREEN}; color: white;"
    )

    def __init__(self, key: Qt.Key, parent: QWidget | None = None) -> None:
        super().__init__(QKeySequence(key).toString(), parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedWidth(self.WIDTH)
        self.setStyleSheet(self._STYLE)
        # Restarted on every press, so quick repeated presses keep the key lit for the full time
        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.setInterval(self.FLASH_DURATION_MS)
        self._flash_timer.timeout.connect(lambda: self.setStyleSheet(self._STYLE))
        shortcut = QShortcut(QKeySequence(key), self)
        shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        shortcut.setAutoRepeat(False)
        shortcut.activated.connect(self._flash)
        shortcut.activated.connect(self.pressed)

    @Slot()
    def _flash(self) -> None:
        self.setStyleSheet(self._PRESSED_STYLE)
        self._flash_timer.start()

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
    AXIS_LABEL_WIDTH = 16
    # Per axis: name, key that moves it in the negative direction, key that moves it positively
    _AXIS_KEYS: tuple[tuple[str, Qt.Key, Qt.Key], ...] = (
        ("X", Qt.Key.Key_Q, Qt.Key.Key_W),
        ("Y", Qt.Key.Key_A, Qt.Key.Key_S),
        ("Z", Qt.Key.Key_Z, Qt.Key.Key_X),
    )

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
        # Activation checkbox above a separator line and the movement settings
        content_layout = QVBoxLayout(self.content_group_box)
        content_layout.setContentsMargins(8, 8, 8, 8)
        content_layout.setSpacing(8)
        self._activation_checkbox = QCheckBox("Keyboard control", self.content_group_box)
        self._activation_checkbox.toggled.connect(self.refresh_serial_connection_state)
        content_layout.addWidget(self._activation_checkbox)
        separator = QFrame(self.content_group_box)
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFrameShadow(QFrame.Shadow.Sunken)
        content_layout.addWidget(separator)
        # Movement settings, enabled as a whole only while keyboard control is armed. Labels in the
        # first column, separators aligned in the second, controls in the third.
        self._movement_settings = QWidget(self.content_group_box)
        # Clicking its blank area takes the focus out of a spin box so the movement keys work again
        self._movement_settings.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        content_layout.addWidget(self._movement_settings)
        layout = QGridLayout(self._movement_settings)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setHorizontalSpacing(6)
        layout.setVerticalSpacing(8)
        layout.setColumnStretch(2, 1)
        # Axis table header, with "−" and "+" above each row's keys and "Step" above its distance
        direction_labels = [QLabel(text, self._movement_settings) for text in ("−", "+")]
        for direction_label in direction_labels:
            direction_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            direction_label.setFixedWidth(_KeyCap.WIDTH)
        step_label = QLabel("Step", self._movement_settings)
        step_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_cell = self._create_axis_cell("", direction_labels)
        layout.addWidget(header_cell, 0, 0)
        layout.addWidget(step_label, 0, 2)
        # One row per axis with its keys and the distance moved per key press. The keys live in the
        # movement settings, so they only respond while keyboard control is armed.
        self._distance_selectors: list[QDoubleSpinBox] = []
        for axis_index, (axis_name, negative_key, positive_key) in enumerate(self._AXIS_KEYS):
            row = axis_index + 1
            key_caps = []
            for key, sign in ((negative_key, -1.0), (positive_key, 1.0)):
                key_cap = _KeyCap(key, self._movement_settings)
                key_cap.pressed.connect(
                    lambda axis_index=axis_index, sign=sign: self._move(axis_index, sign)
                )
                key_caps.append(key_cap)
            axis_cell = self._create_axis_cell(axis_name, key_caps)
            selector = self._create_spin_box(
                self.MINIMUM_DISTANCE_MM,
                self.MAXIMUM_DISTANCE_MM,
                self.DEFAULT_DISTANCE_MM,
                " mm",
            )
            layout.addWidget(axis_cell, row, 0)
            layout.addWidget(QLabel(":", self._movement_settings), row, 1)
            layout.addWidget(selector, row, 2)
            self._distance_selectors.append(selector)
        # Movement speed
        speed_row = len(self._AXIS_KEYS) + 1
        layout.addWidget(QLabel("Speed", self._movement_settings), speed_row, 0)
        layout.addWidget(QLabel(":", self._movement_settings), speed_row, 1)
        self._speed_selector = self._create_spin_box(
            self.MINIMUM_SPEED_MM_S,
            self.MAXIMUM_SPEED_MM_S,
            self.DEFAULT_SPEED_MM_S,
            " mm/s",
        )
        layout.addWidget(self._speed_selector, speed_row, 2)
        self.refresh_serial_connection_state()

    @Slot()
    def refresh_serial_connection_state(self) -> None:
        """Update availability and disarm keyboard control after the last disconnection."""
        has_connection = bool(self._serial_port_monitor.connected_device_ports)
        if not has_connection:
            self._activation_checkbox.setChecked(False)
        self._activation_checkbox.setEnabled(has_connection)
        is_armed = has_connection and self._activation_checkbox.isChecked()
        self._movement_settings.setEnabled(is_armed)

    def _create_axis_cell(self, axis_name: str, keys: list[QLabel]) -> QWidget:
        # Axis name in a fixed-width slot so the keys of every row and the header line up after it
        cell = QWidget(self._movement_settings)
        cell_layout = QHBoxLayout(cell)
        cell_layout.setContentsMargins(0, 0, 0, 0)
        cell_layout.setSpacing(4)
        axis_label = QLabel(axis_name, cell)
        axis_label.setStyleSheet("font-weight: 600;")
        axis_label.setFixedWidth(self.AXIS_LABEL_WIDTH)
        cell_layout.addWidget(axis_label)
        for key in keys:
            cell_layout.addWidget(key, alignment=Qt.AlignmentFlag.AlignVCenter)
        cell_layout.addStretch(1)
        return cell

    def _create_spin_box(
        self,
        minimum: float,
        maximum: float,
        value: float,
        suffix: str,
    ) -> QDoubleSpinBox:
        spin_box = QDoubleSpinBox(self._movement_settings)
        spin_box.setRange(minimum, maximum)
        spin_box.setDecimals(3)
        spin_box.setSingleStep(1.0)
        spin_box.setSuffix(suffix)
        spin_box.setValue(value)
        # Pressing Enter commits the value and hands the focus back so the movement keys work again
        spin_box.lineEdit().returnPressed.connect(self._movement_settings.setFocus)
        return spin_box

    def _move(self, axis_index: int, sign: float) -> None:
        distances = [0.0, 0.0, 0.0]
        distances[axis_index] = sign * self._distance_selectors[axis_index].value()
        self._gcode_controller.move(MovementMode.RELATIVE, *distances, self._speed_selector.value())
