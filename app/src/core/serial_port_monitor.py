"""Serial-port monitoring."""

import json
import os
import queue
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future

from serial import Serial, SerialException
from serial.tools import list_ports
from serial.tools.list_ports_common import ListPortInfo

from src.core.events import Event
from src.core.logging import logger
from src.core.paths import get_fake_serial_ports_dir_path

# --------------------------------------------------------------------------------------------------
# Port discovery
# --------------------------------------------------------------------------------------------------
def _get_available_serial_ports() -> list[ListPortInfo]:
    """Return hardware and registered fake serial ports."""
    return sorted(list_ports.comports() + _get_registered_fake_serial_ports())
# --------------------------------------------------------------------------------------------------
def _get_registered_fake_serial_ports() -> list[ListPortInfo]:
    fake_serial_ports: list[ListPortInfo] = []
    for registration_file_path in get_fake_serial_ports_dir_path().glob("*.json"):
        try:
            registration = json.loads(registration_file_path.read_text(encoding="utf-8"))
            process_id = registration["pid"]
            device_port = registration["device_port"]
            device_name = registration["device_name"]
        except (OSError, ValueError, KeyError):
            continue  # Registration being written or removed
        if not os.path.exists(device_port) or not _is_process_running(process_id):
            continue  # Stale registration
        port = ListPortInfo(device_port)
        port.description = device_name
        fake_serial_ports.append(port)
    return fake_serial_ports
# --------------------------------------------------------------------------------------------------
def _is_process_running(process_id: int) -> bool:
    try:
        os.kill(process_id, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass  # Running under another user
    return True

# --------------------------------------------------------------------------------------------------
# Port monitoring
# --------------------------------------------------------------------------------------------------
_Command = tuple[Callable[..., object], tuple[object, ...], Future]
# --------------------------------------------------------------------------------------------------
class SerialPortMonitor:
    """Track available serial ports and own their open connections.

    A single worker thread owns every serial connection: it runs the commands
    that public methods queue, polls open connections for received data, and
    rescans ports periodically. Only the worker modifies the state; queries
    read it from other threads without a lock, so each query must be a single
    operation on a dict or list (atomic under the GIL), and ``_ports`` must be
    replaced, never modified in place.

    Events are emitted from the worker thread. A subscriber must not block
    waiting for a thread that is itself waiting for the monitor.
    """

    SCAN_INTERVAL_SECONDS = 5.0   # Time between port scans
    POLL_INTERVAL_SECONDS = 0.05  # Time between reads of open connections
    WRITE_TIMEOUT_SECONDS = 1.0   # Max wait per serial write
    STOP_TIMEOUT_SECONDS = 2.0    # Max wait for the worker to stop

    def __init__(self) -> None:
        # Events and their callback arguments
        self.serial_ports_changed = Event()       # (ports: list[ListPortInfo])
        self.serial_connection_changed = Event()  # (device_port: str, connected: bool, baud_rate: int)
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

    # Worker thread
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

    def _scan_ports(self) -> None:
        previous_ports = self._ports
        self._ports = _get_available_serial_ports()
        previous_device_ports = {port.device for port in previous_ports}
        current_device_ports = {port.device for port in self._ports}
        if previous_device_ports == current_device_ports:
            return
        for port in self._ports:
            if port.device not in previous_device_ports:
                logger.info(f"Serial port connected: {self.format_serial_port(port)}")
        for port in previous_ports:
            if port.device not in current_device_ports:
                logger.info(f"Serial port disconnected: {self.format_serial_port(port)}")
                self._close(port.device)
        self.serial_ports_changed.emit(list(self._ports))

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
            connection = Serial(
                port=device_port,
                baudrate=baud_rate,
                timeout=0,
                write_timeout=self.WRITE_TIMEOUT_SECONDS,
            )
        except (OSError, SerialException) as error:
            error_message = f"Could not open serial port at {baud_rate:,} baud: {error}"
            self._errors[device_port] = error_message
            logger.error(f"{error_message} ({device_port})")
            return
        self._connections[device_port] = connection
        self._errors.pop(device_port, None)
        logger.info(f"Serial port opened at {baud_rate} baud: {device_port}")
        self.serial_connection_changed.emit(device_port, True, baud_rate)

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
        self.serial_connection_changed.emit(device_port, False, connection.baudrate)

    def _fail(self, device_port: str, error_message: str) -> None:
        """Record an I/O error and close the connection that raised it."""
        self._errors[device_port] = error_message
        logger.error(f"{error_message} ({device_port})")
        self._close(device_port)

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
            self._log_serial_data("TX", device_port, message)
            written_device_ports.append(device_port)
        return written_device_ports

    def _read_available_data(self) -> None:
        for device_port, connection in list(self._connections.items()):
            try:
                waiting_byte_count = connection.in_waiting
                if not waiting_byte_count:
                    continue
                received_data = connection.read(waiting_byte_count)
            except (OSError, SerialException) as error:
                self._fail(device_port, f"Could not read serial data: {error}")
                continue
            data = self._rx_buffers.pop(device_port, b"") + received_data
            complete_data, _, self._rx_buffers[device_port] = data.rpartition(b"\n")
            message = complete_data.decode("utf-8", errors="replace")
            self._log_serial_data("RX", device_port, message)

    # Formatting
    @staticmethod
    def _log_serial_data(direction: str, device_port: str, message: str) -> None:
        for message_line in message.splitlines():
            logger.info(f"[{direction}] [{device_port}] {message_line}")

    @staticmethod
    def format_serial_port(
        port: ListPortInfo,
        *,
        disconnected: bool = False,
    ) -> str:
        """Return a user-facing serial-port label."""
        device_port = port.device
        device_name = port.description
        if device_name and device_name != "n/a":
            formatted_port = f"{device_name} ({device_port})"
        else:
            formatted_port = device_port
        if disconnected:
            return f"[Disconnected] {formatted_port}"
        return formatted_port
