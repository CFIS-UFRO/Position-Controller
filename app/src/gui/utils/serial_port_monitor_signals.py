"""Qt signals for serial-port monitor events."""

from PySide6.QtCore import QObject, Signal

from src.core.serial_port_monitor import SerialPortMonitor

# --------------------------------------------------------------------------------------------------
# Signals bridge
# --------------------------------------------------------------------------------------------------
class SerialPortMonitorSignals(QObject):
    """Re-emit serial-port monitor events as Qt signals on the GUI thread.

    The monitor may emit from its worker threads; Qt queues those signals to
    the thread this object lives in, so connected widgets run on the GUI thread.
    """

    serial_ports_changed = Signal(list)
    serial_connection_changed = Signal(str, bool, int)
    serial_data_sent = Signal(str, bytes)
    serial_data_received = Signal(str, str)
    serial_io_error = Signal(str, str)

    def __init__(
        self,
        serial_port_monitor: SerialPortMonitor,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._connections = (
            (serial_port_monitor.serial_ports_changed, self.serial_ports_changed.emit),
            (serial_port_monitor.serial_connection_changed, self.serial_connection_changed.emit),
            (serial_port_monitor.serial_data_sent, self.serial_data_sent.emit),
            (serial_port_monitor.serial_data_received, self.serial_data_received.emit),
            (serial_port_monitor.serial_io_error, self.serial_io_error.emit),
        )
        for event, callback in self._connections:
            event.connect(callback)

    def disconnect_from_monitor(self) -> None:
        """Stop forwarding monitor events."""
        for event, callback in self._connections:
            event.disconnect(callback)
