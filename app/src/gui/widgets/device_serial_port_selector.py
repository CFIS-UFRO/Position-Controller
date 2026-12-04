"""Device serial-port selection widget."""

from dataclasses import dataclass

from PySide6.QtCore import Signal, Slot
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QLabel,
    QSizePolicy,
    QSpinBox,
    QWidget,
)
from serial.tools.list_ports_common import ListPortInfo

from src.core.serial_port_monitor import SerialPortMonitor, format_serial_port
from src.gui.widgets.help_group_box import HelpGroupBox

# --------------------------------------------------------------------------------------------------
# Device row
# --------------------------------------------------------------------------------------------------
@dataclass
class _DeviceRow:
    """Widgets and remembered serial port of one device row."""

    label: QLabel
    separator: QLabel
    port_selector: QComboBox
    baud_rate_selector: QComboBox
    remembered_port: ListPortInfo | None = None

    @property
    def widgets(self) -> tuple[QWidget, ...]:
        """Return the row's widgets in grid-column order."""
        return (self.label, self.separator, self.port_selector, self.baud_rate_selector)


# --------------------------------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------------------------------
class DeviceSerialPortSelector(HelpGroupBox):
    """Select a unique serial port for each configured device."""

    configuration_changed = Signal()

    MIN_DEVICE_COUNT = 1
    MAX_DEVICE_COUNT = 8
    BAUD_RATES = (9_600, 19_200, 38_400, 57_600, 115_200, 250_000)
    DEFAULT_BAUD_RATE = 115_200

    def __init__(
        self,
        serial_port_monitor: SerialPortMonitor,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__("Devices Selection", "device-selection", parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        # Serial-port and per-row selection state
        self._available_serial_ports = serial_port_monitor.serial_ports
        self._rows: list[_DeviceRow] = []
        self._updating_selectors = False
        self._selection_enabled = True
        self._last_emitted_configuration: tuple[
            tuple[str | None, ...],
            tuple[int, ...],
            tuple[str, ...],
        ] | None = None
        # Label-and-control grid
        self._grid_layout = QGridLayout(self.content_group_box)
        self._grid_layout.setContentsMargins(8, 8, 8, 8)
        self._grid_layout.setHorizontalSpacing(6)
        self._grid_layout.setVerticalSpacing(8)
        self._grid_layout.setColumnStretch(2, 1)
        self._grid_layout.addWidget(
            QLabel("Number of devices", self.content_group_box),
            0,
            0,
        )
        self._grid_layout.addWidget(QLabel(":", self.content_group_box), 0, 1)
        self._device_count_selector = QSpinBox(self.content_group_box)
        self._device_count_selector.setRange(self.MIN_DEVICE_COUNT, self.MAX_DEVICE_COUNT)
        self._device_count_selector.setValue(self.MIN_DEVICE_COUNT)
        self._device_count_selector.valueChanged.connect(self._set_device_count)
        self._grid_layout.addWidget(self._device_count_selector, 0, 2, 1, 2)
        self._grid_layout.addWidget(QLabel("Serial port", self.content_group_box), 1, 2)
        self._grid_layout.addWidget(QLabel("Baud rate", self.content_group_box), 1, 3)
        self._set_device_count(self._device_count_selector.value())

    def get_selected_device_ports(self) -> list[str | None]:
        """Return the currently selected device ports in row order."""
        return [row.port_selector.currentData() for row in self._rows]

    def get_selected_device_port_baud_rates(self) -> dict[str, int]:
        """Return each selected device port and its configured baud rate."""
        return {
            device_port: row.baud_rate_selector.currentData()
            for row, device_port in zip(self._rows, self.get_selected_device_ports(), strict=True)
            if device_port is not None
        }

    def set_selection_enabled(self, enabled: bool) -> None:
        """Enable or disable the device count, serial-port, and baud selectors."""
        self._selection_enabled = enabled
        self._device_count_selector.setEnabled(enabled)
        for row in self._rows:
            row.port_selector.setEnabled(enabled)
            row.baud_rate_selector.setEnabled(enabled)

    def _set_device_count(self, device_count: int) -> None:
        # Grow or shrink from the end so existing row assignments remain stable.
        while len(self._rows) < device_count:
            self._add_device_row()
        while len(self._rows) > device_count:
            self._remove_device_row()
        self._rebuild_device_port_selectors()

    def _add_device_row(self) -> None:
        # Build one labeled selector with no remembered assignment.
        row_number = len(self._rows) + 1
        label = QLabel(f"Device {row_number}", self.content_group_box)
        separator = QLabel(":", self.content_group_box)
        selector = QComboBox(self.content_group_box)
        selector.addItem("None")
        selector.setEnabled(self._selection_enabled)
        baud_rate_selector = QComboBox(self.content_group_box)
        for baud_rate in self.BAUD_RATES:
            baud_rate_selector.addItem(f"{baud_rate:,}", baud_rate)
        baud_rate_selector.setCurrentIndex(
            baud_rate_selector.findData(self.DEFAULT_BAUD_RATE)
        )
        baud_rate_selector.setEnabled(self._selection_enabled)
        row = _DeviceRow(label, separator, selector, baud_rate_selector)
        selector.currentIndexChanged.connect(lambda: self._handle_device_selection_changed(row))
        baud_rate_selector.currentIndexChanged.connect(self._emit_configuration_changed)
        grid_row = row_number + 1
        for column, widget in enumerate(row.widgets):
            self._grid_layout.addWidget(widget, grid_row, column)
        self._rows.append(row)

    def _remove_device_row(self) -> None:
        # Removing a row also discards its current and remembered assignment.
        row = self._rows.pop()
        for widget in row.widgets:
            self._grid_layout.removeWidget(widget)
            widget.deleteLater()

    @Slot(list)
    def set_available_serial_ports(self, serial_ports: list[ListPortInfo]) -> None:
        """Update the available serial ports and rebuild the device port selectors."""
        self._available_serial_ports = serial_ports
        self._rebuild_device_port_selectors()

    def _handle_device_selection_changed(self, row: _DeviceRow) -> None:
        # Ignore index changes caused while dropdown options are being rebuilt.
        if self._updating_selectors:
            return
        # A user-selected port becomes the reconnection target; None clears it.
        device_port = row.port_selector.currentData()
        row.remembered_port = next(
            (port for port in self._available_serial_ports if port.device == device_port),
            None,
        )
        self._rebuild_device_port_selectors()

    def _rebuild_device_port_selectors(self) -> None:
        # Restore remembered ports only when available and not claimed by an earlier row.
        available_ports = {port.device: port for port in self._available_serial_ports}
        selected_device_ports: list[str | None] = []
        claimed_device_ports: set[str] = set()
        for row in self._rows:
            remembered_device_port = (
                row.remembered_port.device if row.remembered_port is not None else None
            )
            if (
                remembered_device_port is not None
                and remembered_device_port in available_ports
                and remembered_device_port not in claimed_device_ports
            ):
                selected_device_ports.append(remembered_device_port)
                claimed_device_ports.add(remembered_device_port)
                row.remembered_port = available_ports[remembered_device_port]
            else:
                selected_device_ports.append(None)
        # Rebuild each dropdown without treating automatic selections as user input.
        self._updating_selectors = True
        try:
            for row, selected_device_port in zip(self._rows, selected_device_ports, strict=True):
                selector = row.port_selector
                reserved_device_ports = claimed_device_ports - {selected_device_port}
                selector.clear()
                selector.addItem("None")
                # Hide ports reserved by other rows while retaining this row's selection.
                for port in self._available_serial_ports:
                    if port.device in reserved_device_ports:
                        continue
                    selector.addItem(
                        format_serial_port(port),
                        port.device,
                    )
                if selected_device_port is not None:
                    selector.setCurrentIndex(selector.findData(selected_device_port))
                elif row.remembered_port is not None:
                    selector.addItem(
                        f"[Disconnected] {format_serial_port(row.remembered_port)}",
                        row.remembered_port.device,
                    )
                    selector.setCurrentIndex(selector.count() - 1)
                else:
                    selector.setCurrentIndex(0)
        finally:
            self._updating_selectors = False
        self._emit_configuration_changed()

    @Slot()
    def _emit_configuration_changed(self) -> None:
        configuration = (
            tuple(self.get_selected_device_ports()),
            tuple(row.baud_rate_selector.currentData() for row in self._rows),
            tuple(port.device for port in self._available_serial_ports),
        )
        if configuration == self._last_emitted_configuration:
            return
        self._last_emitted_configuration = configuration
        self.configuration_changed.emit()
