"""Communication controls in a fixed column beside tabs for manual movement and sweeps."""

from PySide6.QtCore import Slot
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QTabWidget, QVBoxLayout, QWidget
from serial.tools.list_ports_common import ListPortInfo

from src.core.gcode_controller import GCodeController
from src.core.serial_port_monitor import SerialPortMonitor
from src.gui.widgets.custom_message_control import CustomMessageControl
from src.gui.widgets.device_serial_port_selector import DeviceSerialPortSelector
from src.gui.widgets.keyboard_movement_control import KeyboardMovementControl
from src.gui.widgets.movement_control import MovementControl
from src.gui.widgets.position_display import PositionDisplay
from src.gui.widgets.serial_communication_control import SerialCommunicationControl
from src.gui.widgets.sweep_control import SweepControl

# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class DeviceControlsPanel(QWidget):
    """Arrange the device controls and forward serial-port events to them.

    Device selection, communication, custom messages and the position stay in a fixed column,
    shared by the movement tabs beside it: manual movement and sweeps.
    """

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
        self._custom_message_control = CustomMessageControl(gcode_controller, serial_port_monitor)
        self._sweep_control = SweepControl(gcode_controller, serial_port_monitor)
        # Movement tabs: manual movement with one column per control, and sweeps. Manual movement
        # is locked while a sweep runs, so nothing else moves the devices.
        self._movement_tabs = QTabWidget()
        self._manual_tab_index = self._movement_tabs.addTab(
            self._create_tab(
                self._create_column(self._movement_control),
                self._create_column(self._keyboard_movement_control),
            ),
            "Manual",
        )
        self._movement_tabs.addTab(self._create_tab(self._sweep_control), "Sweep")
        self._sweep_control.running_changed.connect(self._lock_manual_movement)
        # Communication column as wide as its widest control; the movement tabs take the rest
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(self.SPACING)
        communication_column = self._create_column(
            self._device_serial_port_selector,
            self._serial_communication_control,
            self._custom_message_control,
            PositionDisplay(gcode_controller),
        )
        communication_column.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
        layout.addWidget(communication_column)
        layout.addWidget(self._movement_tabs, 1)

    @Slot(list)
    def set_available_serial_ports(self, serial_ports: list[ListPortInfo]) -> None:
        """Update the serial ports offered by the device selector."""
        self._device_serial_port_selector.set_available_serial_ports(serial_ports)

    @Slot()
    def refresh_serial_connection_state(self) -> None:
        """Refresh every control that depends on the serial-connection state."""
        for control in (
            self._serial_communication_control,
            self._movement_control,
            self._keyboard_movement_control,
            self._custom_message_control,
            self._sweep_control,
        ):
            control.refresh_serial_connection_state()

    @Slot(bool)
    def _lock_manual_movement(self, locked: bool) -> None:
        """Disable the manual tab and its page, movement keys included, while a sweep runs."""
        self._movement_tabs.setTabEnabled(self._manual_tab_index, not locked)

    def _create_tab(self, *widgets: QWidget) -> QWidget:
        """Place widgets side by side, with equal widths, on a tab page."""
        tab = QWidget()
        tab_layout = QHBoxLayout(tab)
        tab_layout.setContentsMargins(self.SPACING, self.SPACING, self.SPACING, self.SPACING)
        tab_layout.setSpacing(self.SPACING)
        for widget in widgets:
            tab_layout.addWidget(widget, 1)
        return tab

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
