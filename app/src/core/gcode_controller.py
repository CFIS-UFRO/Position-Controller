"""G-code generation and multi-port command dispatch."""

import math
from enum import Enum

from src.core.serial_port_monitor import SerialPortMonitor

# --------------------------------------------------------------------------------------------------
# Movement modes
# --------------------------------------------------------------------------------------------------
class MovementMode(Enum):
    """Supported G-code positioning modes, valued by their G-code command."""

    ABSOLUTE = "G90"  # Coordinates are target positions
    RELATIVE = "G91"  # Coordinates are offsets from the current position

# --------------------------------------------------------------------------------------------------
# Controller
# --------------------------------------------------------------------------------------------------
class GCodeController:
    """Generate motion G-code and broadcast it through the serial monitor."""

    def __init__(self, serial_port_monitor: SerialPortMonitor) -> None:
        self._serial_port_monitor = serial_port_monitor

    def set_current_position_as_origin(self) -> None:
        """Set the current X, Y, and Z coordinates to zero on every open port."""
        self._send("G92 X0 Y0 Z0")  # Redefine the current position without moving

    def home_all_axes(self) -> None:
        """Home every axis on every open serial port."""
        self._send("G28")  # Move every axis to its endstop

    def move(
        self,
        mode: MovementMode,
        x_mm: float,
        y_mm: float,
        z_mm: float,
        speed_mm_s: float,
    ) -> None:
        """Send a millimetre-based linear movement to every open serial port.

        Units and positioning mode are sent with every movement, so the result
        never depends on modal state left behind by earlier commands.
        """
        if not all(math.isfinite(value) for value in (x_mm, y_mm, z_mm, speed_mm_s)):
            raise ValueError("Movement values must be finite numbers.")
        if speed_mm_s <= 0:
            raise ValueError("Movement speed must be positive.")
        x, y, z, feed_rate = (
            self._format_number(value) for value in (x_mm, y_mm, z_mm, speed_mm_s * 60)
        )
        self._send(
            "G21",  # Units in millimetres
            mode.value,  # G90 (absolute) or G91 (relative)
            f"G1 X{x} Y{y} Z{z} F{feed_rate}",  # Linear move; F is in mm/min
        )

    def _send(self, *commands: str) -> None:
        self._serial_port_monitor.broadcast_write(("\n".join(commands) + "\n").encode("ascii"))

    @staticmethod
    def _format_number(value: float) -> str:
        formatted_value = f"{value:.3f}".rstrip("0").rstrip(".")
        return "0" if formatted_value == "-0" else formatted_value
