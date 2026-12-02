"""G-code generation and multi-port command dispatch."""

import math
import threading
from dataclasses import dataclass
from enum import Enum

from src.core.serial_port_monitor import SerialPortMonitor

# --------------------------------------------------------------------------------------------------
# Movement modes
# --------------------------------------------------------------------------------------------------
class MovementMode(Enum):
    """Supported G-code positioning modes."""

    ABSOLUTE = "absolute"
    RELATIVE = "relative"

# --------------------------------------------------------------------------------------------------
# Per-device state
# --------------------------------------------------------------------------------------------------
@dataclass
class _DeviceGCodeState:
    """Optimistic modal G-code state for one serial device."""

    uses_millimeters: bool = False
    movement_mode: MovementMode | None = None

# --------------------------------------------------------------------------------------------------
# Controller
# --------------------------------------------------------------------------------------------------
class GCodeController:
    """Generate motion G-code and broadcast it through the serial monitor.

    Commands are serialized with a lock, so command sequences sent from
    different threads never interleave.
    """

    def __init__(self, serial_port_monitor: SerialPortMonitor) -> None:
        self._serial_port_monitor = serial_port_monitor
        self._lock = threading.RLock()
        self._device_states = {
            device_port: _DeviceGCodeState()
            for device_port in self._serial_port_monitor.connected_device_ports
        }
        self._serial_port_monitor.serial_connection_changed.connect(
            self.handle_serial_connection_changed
        )

    def set_current_position_as_origin(self) -> None:
        """Set the current X, Y, and Z coordinates to zero on every open port."""
        with self._lock:
            successful_device_ports = self._write_command("G92 X0 Y0 Z0")
            for device_port in successful_device_ports:
                state = self._device_states.get(device_port)
                if state is not None:
                    state.movement_mode = None

    def home_all_axes(self) -> None:
        """Home every axis on every open serial port."""
        with self._lock:
            successful_device_ports = self._write_command("G28")
            for device_port in successful_device_ports:
                state = self._device_states.get(device_port)
                if state is not None:
                    state.movement_mode = None

    def move(
        self,
        mode: MovementMode,
        x_mm: float,
        y_mm: float,
        z_mm: float,
        speed_mm_s: float,
        *,
        force_mode: bool = False,
    ) -> None:
        """Send a millimetre-based linear movement to every open serial port.

        Reapply the positioning mode when ``force_mode`` is true, even when the
        optimistic device state already contains the requested mode.
        """
        with self._lock:
            if not isinstance(mode, MovementMode):
                raise TypeError("Movement mode must be a MovementMode value.")
            coordinates = (x_mm, y_mm, z_mm)
            if any(not math.isfinite(coordinate) for coordinate in coordinates):
                raise ValueError("Movement coordinates must be finite numbers.")
            if not math.isfinite(speed_mm_s) or speed_mm_s <= 0:
                raise ValueError("Movement speed must be a positive finite number.")
            positioning_command = "G90" if mode is MovementMode.ABSOLUTE else "G91"
            feed_rate_mm_min = speed_mm_s * 60
            movement_parameters = (
                f"X{self._format_number(x_mm)} "
                f"Y{self._format_number(y_mm)} "
                f"Z{self._format_number(z_mm)} "
                f"F{self._format_number(feed_rate_mm_min)}"
            )
            target_device_ports = self._serial_port_monitor.connected_device_ports
            for device_port in target_device_ports:
                self._device_states.setdefault(device_port, _DeviceGCodeState())
            millimeter_device_ports = [
                device_port
                for device_port in target_device_ports
                if not self._device_states[device_port].uses_millimeters
            ]
            configured_millimeter_device_ports = self._write_command(
                "G21",
                device_ports=millimeter_device_ports,
            )
            for device_port in configured_millimeter_device_ports:
                state = self._device_states.get(device_port)
                if state is not None:
                    state.uses_millimeters = True
            mode_device_ports: list[str] = []
            for device_port in target_device_ports:
                state = self._device_states.get(device_port)
                if (
                    state is not None
                    and state.uses_millimeters
                    and (force_mode or state.movement_mode is not mode)
                    and self._serial_port_monitor.is_device_connected(device_port)
                ):
                    mode_device_ports.append(device_port)
            configured_mode_device_ports = self._write_command(
                positioning_command,
                device_ports=mode_device_ports,
            )
            for device_port in configured_mode_device_ports:
                state = self._device_states.get(device_port)
                if state is not None:
                    state.movement_mode = mode
            movement_device_ports: list[str] = []
            for device_port in target_device_ports:
                state = self._device_states.get(device_port)
                if (
                    state is not None
                    and state.uses_millimeters
                    and state.movement_mode is mode
                    and self._serial_port_monitor.is_device_connected(device_port)
                ):
                    movement_device_ports.append(device_port)
            self._write_command(
                f"G1 {movement_parameters}",
                device_ports=movement_device_ports,
            )

    def handle_serial_connection_changed(
        self,
        device_port: str,
        connected: bool,
        _baud_rate: int,
    ) -> None:
        """Reset or remove the optimistic G-code state for a serial device."""
        with self._lock:
            if connected:
                self._device_states[device_port] = _DeviceGCodeState()
            else:
                self._device_states.pop(device_port, None)

    def _write_command(
        self,
        command: str,
        *,
        device_ports: list[str] | None = None,
    ) -> list[str]:
        return self._serial_port_monitor.broadcast_write(
            f"{command}\n".encode("ascii"),
            device_ports=device_ports,
        )

    @staticmethod
    def _format_number(value: float) -> str:
        formatted_value = f"{value:.3f}".rstrip("0").rstrip(".")
        return "0" if formatted_value in {"-0", ""} else formatted_value
