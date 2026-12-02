"""Serial-port monitoring helpers."""

import json
import os
import threading
from collections.abc import Callable

from serial import Serial, SerialException, SerialTimeoutException
from serial.tools import list_ports
from serial.tools.list_ports_common import ListPortInfo

from src.core.events import Event
from src.core.logging import logger
from src.core.paths import get_fake_serial_ports_dir_path

# --------------------------------------------------------------------------------------------------
# Serial reader
# --------------------------------------------------------------------------------------------------
class _SerialReaderThread(threading.Thread):
    """Read line-oriented serial data and report it through callbacks."""

    READ_CHUNK_SIZE = 4_096

    def __init__(
        self,
        device_port: str,
        connection: Serial,
        on_data: Callable[["_SerialReaderThread", str], None],
        on_failure: Callable[["_SerialReaderThread", str], None],
    ) -> None:
        super().__init__(name=f"serial-reader:{device_port}", daemon=True)
        self.device_port = device_port
        self._connection = connection
        self._on_data = on_data
        self._on_failure = on_failure
        self._stop_requested = threading.Event()

    def request_stop(self) -> None:
        """Ask the reader loop to finish after its current read."""
        self._stop_requested.set()

    def run(self) -> None:
        pending_data = bytearray()
        while not self._stop_requested.is_set():
            try:
                bytes_to_read = min(
                    max(self._connection.in_waiting, 1),
                    self.READ_CHUNK_SIZE,
                )
                received_data = self._connection.read(bytes_to_read)
            except (OSError, SerialException, TypeError) as error:
                if not self._stop_requested.is_set():
                    self._on_failure(self, str(error))
                return
            if not received_data:
                continue
            pending_data.extend(received_data)
            lines = pending_data.split(b"\n")
            pending_data = lines.pop()
            for line in lines:
                line = line.rstrip(b"\r")
                message = line.decode("utf-8", errors="replace")
                self._on_data(self, message)

# --------------------------------------------------------------------------------------------------
# Port scanner
# --------------------------------------------------------------------------------------------------
class _SerialPortScannerThread(threading.Thread):
    """Call a scan callback periodically until stopped."""

    def __init__(self, interval_seconds: float, on_scan: Callable[[], None]) -> None:
        super().__init__(name="serial-port-scanner", daemon=True)
        self._interval_seconds = interval_seconds
        self._on_scan = on_scan
        self._stop_requested = threading.Event()

    def request_stop(self) -> None:
        """Ask the scan loop to finish without waiting for the next interval."""
        self._stop_requested.set()

    def run(self) -> None:
        while not self._stop_requested.wait(self._interval_seconds):
            try:
                self._on_scan()
            except Exception:
                logger.exception("Serial-port scan failed")

# --------------------------------------------------------------------------------------------------
# Port monitoring
# --------------------------------------------------------------------------------------------------
_Notification = tuple[Event, tuple[object, ...]]
# --------------------------------------------------------------------------------------------------
class SerialPortMonitor:
    """Track available serial ports and own their open connections.

    The monitor scans ports and reads connections in its own threads. Its
    methods are thread-safe and its events may be emitted from any of those
    threads or from the thread that called a method.

    Locking rules:

    - ``_lock`` guards all monitor state and every serial open, write, and close.
    - Never emit an event while holding ``_lock``: collect notifications and
      emit them after releasing it.
    - Never join a thread while holding ``_lock``: that thread may be waiting
      for it.
    - Never call a method that emits events (such as ``close_connection``)
      while holding ``_lock``, since it would emit with the lock still held.
    """

    SCAN_INTERVAL_SECONDS = 5.0        # Time between port scans
    SCAN_STOP_TIMEOUT_SECONDS = 1.0    # Max wait for the scanner to stop
    READ_TIMEOUT_SECONDS = 0.1         # Max wait per serial read
    WRITE_TIMEOUT_SECONDS = 1.0        # Max wait per serial write
    READER_STOP_TIMEOUT_SECONDS = 1.0  # Max wait for a reader to stop

    def __init__(self) -> None:
        # Events and their callback arguments
        self.serial_ports_changed = Event()       # (ports: list[ListPortInfo])
        self.serial_connection_changed = Event()  # (device_port: str, connected: bool, baud_rate: int)
        self.serial_data_sent = Event()           # (device_port: str, data: bytes)
        self.serial_data_received = Event()       # (device_port: str, line: str)
        self.serial_io_error = Event()            # (device_port: str, error: str)
        self._lock = threading.RLock()
        self._serial_ports: list[ListPortInfo] = []
        self._serial_connections: dict[str, Serial] = {}
        self._serial_readers: dict[str, _SerialReaderThread] = {}
        self._connection_errors: dict[str, str] = {}
        self._scan_thread: _SerialPortScannerThread | None = None

    @property
    def serial_ports(self) -> list[ListPortInfo]:
        """Return a copy of the latest available serial-port list."""
        with self._lock:
            return self._serial_ports.copy()

    def is_device_available(self, device_port: str) -> bool:
        """Return whether a device port is currently available."""
        with self._lock:
            return any(port.device == device_port for port in self._serial_ports)

    @property
    def connected_device_ports(self) -> list[str]:
        """Return the device ports of all open serial connections."""
        with self._lock:
            return [
                device_port
                for device_port, connection in self._serial_connections.items()
                if connection.is_open
            ]

    def is_device_connected(self, device_port: str) -> bool:
        """Return whether a device port has an open connection."""
        with self._lock:
            connection = self._serial_connections.get(device_port)
            return connection is not None and connection.is_open

    def get_connection_error(self, device_port: str) -> str | None:
        """Return the most recent connection error for a device port."""
        with self._lock:
            return self._connection_errors.get(device_port)

    @property
    def is_scanning(self) -> bool:
        """Return whether periodic port scanning is active."""
        with self._lock:
            return self._scan_thread is not None

    def start_scanning(self) -> bool:
        """Scan ports now, start periodic scanning, and return whether it was started."""
        with self._lock:
            if self._scan_thread is not None:
                return False
            scan_thread = _SerialPortScannerThread(
                self.SCAN_INTERVAL_SECONDS,
                self._scan_ports,
            )
            self._scan_thread = scan_thread
        self._scan_ports()
        scan_thread.start()
        return True

    def stop_scanning(self) -> bool:
        """Stop periodic scanning and return whether it was stopped."""
        with self._lock:
            scan_thread = self._scan_thread
            if scan_thread is None:
                return False
            self._scan_thread = None
            scan_thread.request_stop()
        if scan_thread is not threading.current_thread() and scan_thread.is_alive():
            scan_thread.join(self.SCAN_STOP_TIMEOUT_SECONDS)
            if scan_thread.is_alive():
                logger.warning("Serial-port scanner did not stop promptly")
        return True

    def _scan_ports(self) -> None:
        serial_ports = self.get_available_serial_ports()
        readers: list[_SerialReaderThread] = []
        notifications: list[_Notification] = []
        with self._lock:
            previous_ports = {port.device: port for port in self._serial_ports}
            current_ports = {port.device: port for port in serial_ports}
            added_device_ports = sorted(current_ports.keys() - previous_ports.keys())
            removed_device_ports = sorted(previous_ports.keys() - current_ports.keys())
            for device_port in added_device_ports:
                formatted_port = self.format_serial_port(current_ports[device_port])
                logger.info(f"Serial port connected: {formatted_port}")
            for device_port in removed_device_ports:
                formatted_port = self.format_serial_port(previous_ports[device_port])
                logger.info(f"Serial port disconnected: {formatted_port}")
            self._serial_ports = serial_ports
            for device_port in removed_device_ports:
                reader = self._close_connection_locked(device_port, notifications)
                if reader is not None:
                    readers.append(reader)
                self._connection_errors.pop(device_port, None)
            if previous_ports.keys() != current_ports.keys():
                notifications.append((self.serial_ports_changed, (serial_ports.copy(),)))
        self._finish(readers, notifications)

    @staticmethod
    def get_available_serial_ports() -> list[ListPortInfo]:
        """Return hardware and registered fake serial ports."""
        serial_ports = {port.device: port for port in list_ports.comports()}
        for port in SerialPortMonitor._get_registered_fake_serial_ports():
            serial_ports.setdefault(port.device, port)
        return sorted(serial_ports.values())

    @staticmethod
    def _get_registered_fake_serial_ports() -> list[ListPortInfo]:
        fake_serial_ports: list[ListPortInfo] = []
        for registration_file_path in sorted(get_fake_serial_ports_dir_path().glob("*.json")):
            try:
                registration = json.loads(registration_file_path.read_text(encoding="utf-8"))
                process_id = int(registration["pid"])
                device_port = str(registration["device_port"])
                device_name = str(registration["device_name"])
            except (OSError, ValueError, KeyError, TypeError):
                continue  # Unreadable or malformed registration
            if (
                process_id <= 0  # os.kill(0, ...) would target the process group
                or not os.path.exists(device_port)
                or not SerialPortMonitor._is_process_running(process_id)
            ):
                continue  # Stale registration
            port = ListPortInfo(device_port)
            port.description = device_name
            fake_serial_ports.append(port)
        return fake_serial_ports

    @staticmethod
    def _is_process_running(process_id: int) -> bool:
        try:
            os.kill(process_id, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        except OSError:
            return False
        return True

    def open_connection(self, device_port: str, baud_rate: int) -> bool:
        """Open and store a serial connection, returning whether it is open."""
        if (
            not isinstance(baud_rate, int)
            or isinstance(baud_rate, bool)
            or baud_rate <= 0
        ):
            raise ValueError("Baud rate must be a positive integer.")
        readers: list[_SerialReaderThread] = []
        notifications: list[_Notification] = []
        with self._lock:
            if not self.is_device_available(device_port):
                self._connection_errors.pop(device_port, None)
                return False
            connection = self._serial_connections.get(device_port)
            if (
                connection is not None
                and connection.is_open
                and connection.baudrate == baud_rate
            ):
                self._connection_errors.pop(device_port, None)
                return True
            reader = self._close_connection_locked(device_port, notifications)
            if reader is not None:
                readers.append(reader)
            try:
                connection = Serial(
                    port=device_port,
                    baudrate=baud_rate,
                    timeout=self.READ_TIMEOUT_SECONDS,
                    write_timeout=self.WRITE_TIMEOUT_SECONDS,
                )
            except (OSError, SerialException) as error:
                error_message = f"Could not open serial port at {baud_rate:,} baud: {error}"
                self._connection_errors[device_port] = error_message
                logger.error(f"{error_message} ({device_port})")
                notifications.append((self.serial_io_error, (device_port, error_message)))
                is_open = False
            else:
                self._serial_connections[device_port] = connection
                self._start_reader_locked(device_port, connection)
                self._connection_errors.pop(device_port, None)
                logger.info(f"Serial port opened at {baud_rate} baud: {device_port}")
                notifications.append((self.serial_connection_changed, (device_port, True, baud_rate)))
                is_open = True
        self._finish(readers, notifications)
        return is_open

    def close_connection(self, device_port: str) -> bool:
        """Close and forget a serial connection, returning whether one existed."""
        notifications: list[_Notification] = []
        with self._lock:
            had_connection = device_port in self._serial_connections
            reader = self._close_connection_locked(device_port, notifications)
        self._finish([reader] if reader is not None else [], notifications)
        return had_connection

    def close_all_connections(self) -> bool:
        """Close every stored serial connection and clear connection errors."""
        readers: list[_SerialReaderThread] = []
        notifications: list[_Notification] = []
        with self._lock:
            had_connections = bool(self._serial_connections)
            for device_port in list(self._serial_connections):
                reader = self._close_connection_locked(device_port, notifications)
                if reader is not None:
                    readers.append(reader)
            self._connection_errors.clear()
        self._finish(readers, notifications)
        return had_connections

    def synchronize_connections(self, device_port_baud_rates: dict[str, int]) -> None:
        """Keep open connections aligned with the requested device ports."""
        requested_device_ports = set(device_port_baud_rates)
        with self._lock:
            open_device_ports = list(self._serial_connections)
        for device_port in open_device_ports:
            if device_port not in requested_device_ports or not self.is_device_available(device_port):
                self.close_connection(device_port)
        for device_port, baud_rate in device_port_baud_rates.items():
            if not self.is_device_available(device_port):
                with self._lock:
                    self._connection_errors.pop(device_port, None)
                continue
            self.open_connection(device_port, baud_rate)

    def _start_reader_locked(self, device_port: str, connection: Serial) -> None:
        reader = _SerialReaderThread(
            device_port,
            connection,
            self._handle_data_received,
            self._handle_reader_failure,
        )
        self._serial_readers[device_port] = reader
        reader.start()

    def _close_connection_locked(
        self,
        device_port: str,
        notifications: list[_Notification],
    ) -> _SerialReaderThread | None:
        """Close and forget a connection while holding the lock; return its reader to join."""
        connection = self._serial_connections.pop(device_port, None)
        if connection is None:
            return None
        baud_rate = int(connection.baudrate)
        reader = self._serial_readers.pop(device_port, None)
        if reader is not None:
            reader.request_stop()
            try:
                connection.cancel_read()
            except (AttributeError, OSError, SerialException):
                pass
        try:
            connection.close()
        except (OSError, SerialException) as error:
            logger.warning(f"Could not close serial port {device_port}: {error}")
        else:
            logger.info(f"Serial port closed: {device_port}")
        notifications.append((self.serial_connection_changed, (device_port, False, baud_rate)))
        return reader

    def _finish(
        self,
        readers: list[_SerialReaderThread],
        notifications: list[_Notification],
    ) -> None:
        """Join stopped readers and emit queued events without holding the lock."""
        current_thread = threading.current_thread()
        for reader in readers:
            if reader is current_thread:
                continue
            reader.join(self.READER_STOP_TIMEOUT_SECONDS)
            if reader.is_alive():
                logger.warning(f"Serial reader did not stop promptly: {reader.device_port}")
        for event, args in notifications:
            event.emit(*args)

    def broadcast_write(
        self,
        data: bytes,
        *,
        device_ports: list[str] | None = None,
    ) -> list[str]:
        """Write bytes to requested open connections and return the successful device ports."""
        if not isinstance(data, bytes) or not data:
            raise ValueError("Serial data must be a non-empty bytes object.")
        successful_device_ports: list[str] = []
        failed_device_ports: list[tuple[str, str]] = []
        with self._lock:
            target_device_ports = (
                self.connected_device_ports
                if device_ports is None
                else list(dict.fromkeys(device_ports))
            )
            for device_port in target_device_ports:
                connection = self._serial_connections.get(device_port)
                if connection is None or not connection.is_open:
                    continue
                try:
                    written_byte_count = connection.write(data)
                    if written_byte_count != len(data):
                        raise SerialTimeoutException(
                            f"Wrote {written_byte_count} of {len(data)} bytes."
                        )
                except (OSError, SerialException) as error:
                    error_message = f"Could not write serial data: {error}"
                    self._connection_errors[device_port] = error_message
                    failed_device_ports.append((device_port, error_message))
                    continue
                successful_device_ports.append(device_port)
        for device_port, error_message in failed_device_ports:
            logger.error(f"{error_message} ({device_port})")
            self.serial_io_error.emit(device_port, error_message)
            self.close_connection(device_port)
        message = data.decode("utf-8", errors="replace")
        for device_port in successful_device_ports:
            self._log_serial_data("TX", device_port, message)
            self.serial_data_sent.emit(device_port, data)
        return successful_device_ports

    def _handle_data_received(self, reader: _SerialReaderThread, message: str) -> None:
        with self._lock:
            if self._serial_readers.get(reader.device_port) is not reader:
                return
        self._log_serial_data("RX", reader.device_port, message)
        self.serial_data_received.emit(reader.device_port, message)

    def _handle_reader_failure(self, reader: _SerialReaderThread, error_message: str) -> None:
        device_port = reader.device_port
        notifications: list[_Notification] = []
        formatted_error = f"Could not read serial data: {error_message}"
        with self._lock:
            if self._serial_readers.get(device_port) is not reader:
                return
            self._connection_errors[device_port] = formatted_error
            logger.error(f"{formatted_error} ({device_port})")
            notifications.append((self.serial_io_error, (device_port, formatted_error)))
            self._close_connection_locked(device_port, notifications)
        self._finish([], notifications)

    @staticmethod
    def _log_serial_data(direction: str, device_port: str, message: str) -> None:
        for message_line in message.splitlines() or [""]:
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
