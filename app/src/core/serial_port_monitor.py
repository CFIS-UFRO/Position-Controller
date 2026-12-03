"""Serial-port monitoring."""

import queue
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future
from enum import Enum

from serial import Serial, SerialException, serial_for_url
from serial.tools import list_ports
from serial.tools.list_ports_common import ListPortInfo

from src.core.logging import logger

# --------------------------------------------------------------------------------------------------
# Port discovery
# --------------------------------------------------------------------------------------------------
# Test port: pyserial's in-process loopback (TX wired to RX)
_LOOPBACK_PORT = ListPortInfo("loop://")
_LOOPBACK_PORT_LABEL = "Test port (echo)"

# --------------------------------------------------------------------------------------------------
def _get_available_serial_ports() -> list[ListPortInfo]:
    """Return hardware serial ports followed by the loopback test port."""
    return sorted(list_ports.comports()) + [_LOOPBACK_PORT]

# --------------------------------------------------------------------------------------------------
def format_serial_port(port: ListPortInfo) -> str:
    """Return a user-facing serial-port label."""
    if port.device == _LOOPBACK_PORT.device:
        return _LOOPBACK_PORT_LABEL
    if port.description and port.description != "n/a":
        return f"{port.description} ({port.device})"
    return port.device

# --------------------------------------------------------------------------------------------------
# Port monitoring
# --------------------------------------------------------------------------------------------------
class SerialActivity(Enum):
    """Kind of serial activity reported to the ``on_serial_activity`` subscriber."""

    PORT_DETECTED = "detected"  # Text: port label
    PORT_REMOVED = "removed"    # Text: port label
    OPENED = "opened"           # Text: baud rate
    CLOSED = "closed"           # Text: empty
    FAILED = "failed"           # Text: error message
    TX = "TX"                   # Text: sent data
    RX = "RX"                   # Text: received complete lines
# --------------------------------------------------------------------------------------------------
_Command = tuple[Callable[..., object], tuple[object, ...], Future]
PortsChangedCallback = Callable[[list[ListPortInfo]], None]
ConnectionChangedCallback = Callable[[str, bool, int], None]  # (device_port, connected, baud_rate)
SerialActivityCallback = Callable[[SerialActivity, str, str], None]  # (activity, device_port, text)
# --------------------------------------------------------------------------------------------------
class SerialPortMonitor:
    """Track available serial ports and own their open connections.

    A single worker thread owns every serial connection: it runs the commands
    that public methods queue, polls open connections for received data, and
    rescans ports periodically. Only the worker modifies the state; queries
    read it from other threads without a lock, so each query must be a single
    operation on a dict or list (atomic under the GIL), and ``_ports`` must be
    replaced, never modified in place.

    Subscriber callbacks are called from the worker thread. A subscriber must
    not block waiting for a thread that is itself waiting for the monitor.
    """

    SCAN_INTERVAL_SECONDS = 5.0   # Time between port scans
    POLL_INTERVAL_SECONDS = 0.05  # Time between reads of open connections
    WRITE_TIMEOUT_SECONDS = 1.0   # Max wait per serial write
    STOP_TIMEOUT_SECONDS = 2.0    # Max wait for the worker to stop

    def __init__(self) -> None:
        # Optional subscribers, called from the worker thread
        self._on_serial_ports_changed: PortsChangedCallback | None = None
        self._on_serial_connection_changed: ConnectionChangedCallback | None = None
        self._on_serial_activity: SerialActivityCallback | None = None
        # Worker thread and the commands queued for it (None stops it)
        self._commands: queue.Queue[_Command | None] = queue.Queue()
        self._thread: threading.Thread | None = None
        # Modified only by the worker thread
        self._ports: list[ListPortInfo] = []
        self._connections: dict[str, Serial] = {}
        self._rx_buffers: dict[str, bytes] = {}  # Partial received lines
        self._errors: dict[str, str] = {}

    # Lifecycle
    def start(self) -> None:
        """Start the worker thread and wait for the first port scan."""
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, name="serial-port-monitor", daemon=True)
        self._thread.start()
        self._call(self._scan_ports)

    def stop(self) -> None:
        """Close every connection and stop the worker thread."""
        thread = self._thread
        if thread is None:
            return
        self._commands.put(None)
        thread.join(self.STOP_TIMEOUT_SECONDS)
        if thread.is_alive():
            logger.warning("Serial-port monitor did not stop promptly")
        self._thread = None

    # Subscription (any thread; waits for the worker)
    def subscribe(
        self,
        *,
        on_serial_ports_changed: PortsChangedCallback | None = None,
        on_serial_connection_changed: ConnectionChangedCallback | None = None,
        on_serial_activity: SerialActivityCallback | None = None,
    ) -> None:
        """Set the subscribers and report the current ports to them as just detected.

        The worker runs both steps together, so no port change falls between the
        reported ports and the events that follow.
        """
        self._call(
            self._subscribe,
            on_serial_ports_changed,
            on_serial_connection_changed,
            on_serial_activity,
        )

    def unsubscribe(self) -> None:
        """Remove every subscriber; once this returns, no subscriber is being called."""
        self._call(self._subscribe, None, None, None)

    # Queries (any thread)
    @property
    def serial_ports(self) -> list[ListPortInfo]:
        """Return the latest available serial-port list."""
        return list(self._ports)

    def is_device_available(self, device_port: str) -> bool:
        """Return whether a device port is currently available."""
        return any(port.device == device_port for port in self._ports)

    @property
    def connected_device_ports(self) -> list[str]:
        """Return the device ports of all open serial connections."""
        return list(self._connections)

    def is_device_connected(self, device_port: str) -> bool:
        """Return whether a device port has an open connection."""
        return device_port in self._connections

    def get_connection_error(self, device_port: str) -> str | None:
        """Return the most recent connection error for a device port."""
        return self._errors.get(device_port)

    # Commands (any thread; they wait for the worker)
    def synchronize_connections(self, device_port_baud_rates: dict[str, int]) -> None:
        """Open the requested device ports at their baud rates and close every other one."""
        self._call(self._synchronize, dict(device_port_baud_rates))

    def close_all_connections(self) -> None:
        """Close every serial connection."""
        self._call(self._synchronize, {})

    def broadcast_write(
        self,
        data: bytes,
        *,
        device_ports: list[str] | None = None,
    ) -> list[str]:
        """Write bytes to the given (default: all) open connections and return those written."""
        return self._call(self._write, data, device_ports)

    def _call[T](self, function: Callable[..., T], *args: object) -> T:
        if threading.current_thread() is self._thread:
            return function(*args)
        if self._thread is None or not self._thread.is_alive():
            raise RuntimeError("The serial-port monitor is not running.")
        future: Future[T] = Future()
        self._commands.put((function, args, future))
        return future.result()

    # Worker thread: loop
    def _run(self) -> None:
        next_scan_time = time.monotonic() + self.SCAN_INTERVAL_SECONDS
        while True:
            try:
                command = self._commands.get(timeout=self.POLL_INTERVAL_SECONDS)
            except queue.Empty:
                pass
            else:
                if command is None:
                    break
                function, args, future = command
                try:
                    future.set_result(function(*args))
                except Exception as error:
                    future.set_exception(error)
            self._run_step(self._read_available_data)
            if time.monotonic() >= next_scan_time:
                self._run_step(self._scan_ports)
                next_scan_time = time.monotonic() + self.SCAN_INTERVAL_SECONDS
        self._run_step(self._synchronize, {})  # Close every connection

    @staticmethod
    def _run_step(step: Callable[..., None], *args: object) -> None:
        try:
            step(*args)
        except Exception:
            logger.exception("Serial-port monitor step failed")

    @staticmethod
    def _notify(callback: Callable[..., None] | None, *args: object) -> None:
        """Call an optional subscriber, logging failures without stopping the worker step."""
        if callback is None:
            return
        try:
            callback(*args)
        except Exception:
            logger.exception(f"Serial-port monitor callback failed: {callback!r}")

    def _notify_activity(self, activity: SerialActivity, device_port: str, text: str) -> None:
        self._notify(self._on_serial_activity, activity, device_port, text)

    # Worker thread: subscription
    def _subscribe(
        self,
        on_serial_ports_changed: PortsChangedCallback | None,
        on_serial_connection_changed: ConnectionChangedCallback | None,
        on_serial_activity: SerialActivityCallback | None,
    ) -> None:
        self._on_serial_ports_changed = on_serial_ports_changed
        self._on_serial_connection_changed = on_serial_connection_changed
        self._on_serial_activity = on_serial_activity
        for port in self._ports:
            port_label = format_serial_port(port)
            self._notify_activity(SerialActivity.PORT_DETECTED, port.device, port_label)
        self._notify(self._on_serial_ports_changed, list(self._ports))

    # Worker thread: ports and connections
    def _scan_ports(self) -> None:
        previous_ports = self._ports
        self._ports = _get_available_serial_ports()
        previous_device_ports = {port.device for port in previous_ports}
        current_device_ports = {port.device for port in self._ports}
        if previous_device_ports == current_device_ports:
            return
        for port in self._ports:
            if port.device not in previous_device_ports:
                port_label = format_serial_port(port)
                logger.info(f"Serial port connected: {port_label}")
                self._notify_activity(SerialActivity.PORT_DETECTED, port.device, port_label)
        for port in previous_ports:
            if port.device not in current_device_ports:
                port_label = format_serial_port(port)
                logger.info(f"Serial port disconnected: {port_label}")
                self._notify_activity(SerialActivity.PORT_REMOVED, port.device, port_label)
                self._close(port.device)
        self._notify(self._on_serial_ports_changed, list(self._ports))

    def _synchronize(self, device_port_baud_rates: dict[str, int]) -> None:
        for device_port in list(self._connections):
            if device_port not in device_port_baud_rates:
                self._close(device_port)
        for device_port, baud_rate in device_port_baud_rates.items():
            if self.is_device_available(device_port):
                self._open(device_port, baud_rate)

    def _open(self, device_port: str, baud_rate: int) -> None:
        connection = self._connections.get(device_port)
        if connection is not None:
            if connection.baudrate == baud_rate:
                return
            self._close(device_port)
        try:
            connection = serial_for_url(
                device_port,
                baudrate=baud_rate,
                timeout=0,
                write_timeout=self.WRITE_TIMEOUT_SECONDS,
            )
        except (OSError, SerialException) as error:
            self._fail(device_port, f"Could not open serial port at {baud_rate:,} baud: {error}")
            return
        self._connections[device_port] = connection
        self._errors.pop(device_port, None)
        logger.info(f"Serial port opened at {baud_rate:,} baud: {device_port}")
        self._notify_activity(SerialActivity.OPENED, device_port, f"{baud_rate:,} baud")
        self._notify(self._on_serial_connection_changed, device_port, True, baud_rate)

    def _close(self, device_port: str) -> None:
        connection = self._connections.pop(device_port, None)
        if connection is None:
            return
        self._rx_buffers.pop(device_port, None)
        try:
            connection.close()
        except (OSError, SerialException) as error:
            logger.warning(f"Could not close serial port {device_port}: {error}")
        else:
            logger.info(f"Serial port closed: {device_port}")
        self._notify_activity(SerialActivity.CLOSED, device_port, "")
        self._notify(self._on_serial_connection_changed, device_port, False, connection.baudrate)

    def _fail(self, device_port: str, error_message: str) -> None:
        """Record an I/O error and close the device port's connection, if any."""
        self._errors[device_port] = error_message
        logger.error(f"{error_message} ({device_port})")
        self._notify_activity(SerialActivity.FAILED, device_port, error_message)
        self._close(device_port)

    # Worker thread: data transfer
    def _write(self, data: bytes, device_ports: list[str] | None) -> list[str]:
        target_device_ports = list(self._connections) if device_ports is None else device_ports
        message = data.decode("utf-8", errors="replace")
        written_device_ports: list[str] = []
        for device_port in target_device_ports:
            connection = self._connections.get(device_port)
            if connection is None:
                continue
            try:
                connection.write(data)
            except (OSError, SerialException) as error:
                self._fail(device_port, f"Could not write serial data: {error}")
                continue
            self._report_serial_data(SerialActivity.TX, device_port, message)
            written_device_ports.append(device_port)
        return written_device_ports

    def _read_available_data(self) -> None:
        for device_port, connection in list(self._connections.items()):
            try:
                received_data = connection.read_all()
            except (OSError, SerialException) as error:
                self._fail(device_port, f"Could not read serial data: {error}")
                continue
            if not received_data:
                continue
            data = self._rx_buffers.get(device_port, b"") + received_data
            complete_data, _, self._rx_buffers[device_port] = data.rpartition(b"\n")
            message = complete_data.decode("utf-8", errors="replace")
            self._report_serial_data(SerialActivity.RX, device_port, message)

    def _report_serial_data(self, direction: SerialActivity, device_port: str, message: str) -> None:
        """Log each line of transferred data and notify the activity subscriber once."""
        message_lines = message.splitlines()
        if not message_lines:
            return
        for message_line in message_lines:
            logger.info(f"[{direction.value}] [{device_port}] {message_line}")
        self._notify_activity(direction, device_port, message)
