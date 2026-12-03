"""G-code generation and multi-port command dispatch."""

import math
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

    Send commands from a single thread (the GUI thread), so command sequences
    never interleave. Connection changes may arrive from the monitor's worker
    thread; they only drop a device's state, which is safe without a lock.
    """

    def __init__(self, serial_port_monitor: SerialPortMonitor) -> None:
        self._serial_port_monitor = serial_port_monitor
        self._device_states: dict[str, _DeviceGCodeState] = {}
        self._serial_port_monitor.serial_connection_changed.connect(
            self.handle_serial_connection_changed
        )

    def set_current_position_as_origin(self) -> None:
        """Set the current X, Y, and Z coordinates to zero on every open port."""
        for device_port in self._write_command("G92 X0 Y0 Z0"):
            self._device_states.pop(device_port, None)

    def home_all_axes(self) -> None:
        """Home every axis on every open serial port."""
        for device_port in self._write_command("G28"):
            self._device_states.pop(device_port, None)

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
        if any(not math.isfinite(coordinate) for coordinate in (x_mm, y_mm, z_mm)):
            raise ValueError("Movement coordinates must be finite numbers.")
        if not math.isfinite(speed_mm_s) or speed_mm_s <= 0:
            raise ValueError("Movement speed must be a positive finite number.")
        positioning_command = "G90" if mode is MovementMode.ABSOLUTE else "G91"
        movement_command = (
            f"G1 X{self._format_number(x_mm)} "
            f"Y{self._format_number(y_mm)} "
            f"Z{self._format_number(z_mm)} "
            f"F{self._format_number(speed_mm_s * 60)}"
        )
        for device_port in self._serial_port_monitor.connected_device_ports:
            state = self._device_states.setdefault(device_port, _DeviceGCodeState())
            commands: list[str] = []
            if not state.uses_millimeters:
                commands.append("G21")
            if force_mode or state.movement_mode is not mode:
                commands.append(positioning_command)
            commands.append(movement_command)
            if self._write_command("\n".join(commands), device_ports=[device_port]):
                state.uses_millimeters = True
                state.movement_mode = mode

    def handle_serial_connection_changed(
        self,
        device_port: str,
        _connected: bool,
        _baud_rate: int,
    ) -> None:
        """Forget the optimistic G-code state of a device that connected or disconnected."""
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
