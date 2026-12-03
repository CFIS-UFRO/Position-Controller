"""Qt signals for serial-port monitor events."""

from PySide6.QtCore import QObject, Signal

from src.core.serial_port_monitor import SerialPortMonitor

# --------------------------------------------------------------------------------------------------
# Signals bridge
# --------------------------------------------------------------------------------------------------
class SerialPortMonitorSignals(QObject):
    """Re-emit serial-port monitor events as Qt signals on the GUI thread.

    The monitor emits from its worker thread; Qt queues those signals to
    the thread this object lives in, so connected widgets run on the GUI thread.
    """

    serial_ports_changed = Signal(list)
    serial_connection_changed = Signal(str, bool, int)
    serial_activity = Signal(object, str, str)  # (SerialActivity, device_port, text)

    def __init__(
        self,
        serial_port_monitor: SerialPortMonitor,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._serial_port_monitor = serial_port_monitor

    def connect_to_monitor(self) -> None:
        """Start forwarding monitor events; connect the signals first, or early events are lost."""
        self._serial_port_monitor.on_serial_ports_changed = self.serial_ports_changed.emit
        self._serial_port_monitor.on_serial_connection_changed = self.serial_connection_changed.emit
        self._serial_port_monitor.on_serial_activity = self.serial_activity.emit

    def disconnect_from_monitor(self) -> None:
        """Stop forwarding monitor events."""
        self._serial_port_monitor.on_serial_ports_changed = None
        self._serial_port_monitor.on_serial_connection_changed = None
        self._serial_port_monitor.on_serial_activity = None
