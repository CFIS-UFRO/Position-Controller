"""G-code generation and multi-port command dispatch."""

import math
from collections.abc import Callable
from enum import Enum

from src.core.serial_port_monitor import SerialPortMonitor
from src.core.sweep import Point

PositionChangedCallback = Callable[[Point | None], None]  # (last commanded position or None)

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
    """Generate motion G-code and broadcast it through the serial monitor.

    It is used from the GUI thread, so its subscriber is called there too.
    """

    def __init__(self, serial_port_monitor: SerialPortMonitor) -> None:
        self._serial_port_monitor = serial_port_monitor
        # X, Y, Z in mm from the origin where the sent commands leave the devices, None if unknown
        self._last_commanded_position: Point | None = None
        # Optional subscriber, called when the last commanded position changes
        self._on_last_commanded_position_changed: PositionChangedCallback | None = None

    # Subscription
    def subscribe(self, on_last_commanded_position_changed: PositionChangedCallback) -> None:
        """Set the subscriber called with the new last commanded position when it changes."""
        self._on_last_commanded_position_changed = on_last_commanded_position_changed

    # Last commanded position
    @property
    def last_commanded_position(self) -> Point | None:
        """Return where the devices should be once they finish the commands sent so far.

        It is an absolute X, Y, Z position in millimetres from the origin. The controller works it
        out from the movements it sent, since it does not assume position feedback from the
        devices: a device that is still moving, or that skipped steps, can be elsewhere.

        It is None when unknown: at startup, and after ``forget_last_commanded_position``.
        """
        return self._last_commanded_position

    def forget_last_commanded_position(self) -> None:
        """Mark the position as unknown, for example after a command sent from elsewhere."""
        self._set_last_commanded_position(None)

    def set_current_position_as_origin(self) -> None:
        """Set the current X, Y, and Z coordinates to zero on every open port."""
        self._send("G92 X0 Y0 Z0")  # Redefine the current position without moving
        self._set_last_commanded_position((0.0, 0.0, 0.0))

    def go_to_home_and_set_as_origin(self) -> None:
        """Home every axis on every open port, which also makes the home the origin.

        Homing clears any origin previously set with ``G92``.
        """
        self._send("G28")  # Move every axis to its endstop
        self._set_last_commanded_position((0.0, 0.0, 0.0))

    def go_to_origin(self, speed_mm_s: float) -> None:
        """Move every open port to X0 Y0 Z0 in absolute coordinates."""
        self.move(MovementMode.ABSOLUTE, 0.0, 0.0, 0.0, speed_mm_s)

    def move(
        self,
        mode: MovementMode,
        x_mm: float,
        y_mm: float,
        z_mm: float,
        speed_mm_s: float,
    ) -> None:
        """Send a millimetre-based linear movement to every open serial port."""
        if not all(math.isfinite(value) for value in (x_mm, y_mm, z_mm, speed_mm_s)):
            raise ValueError("Movement values must be finite numbers.")
        if speed_mm_s <= 0:
            raise ValueError("Movement speed must be positive.")
        self._send(
            "G21",  # Units in millimetres
            mode.value,  # G90 (absolute) or G91 (relative)
            f"G1 X{x_mm:.3f} Y{y_mm:.3f} Z{z_mm:.3f} F{speed_mm_s * 60:.3f}",  # F is in mm/min
        )
        if mode is MovementMode.ABSOLUTE:
            self._set_last_commanded_position((x_mm, y_mm, z_mm))
        elif self._last_commanded_position is not None:
            x0_mm, y0_mm, z0_mm = self._last_commanded_position
            self._set_last_commanded_position((x0_mm + x_mm, y0_mm + y_mm, z0_mm + z_mm))

    def _set_last_commanded_position(self, position: Point | None) -> None:
        """Store the position and tell the subscriber when it changed."""
        if position == self._last_commanded_position:
            return
        self._last_commanded_position = position
        if self._on_last_commanded_position_changed is not None:
            self._on_last_commanded_position_changed(position)

    def _send(self, *commands: str) -> None:
        self._serial_port_monitor.broadcast_write(("\n".join(commands) + "\n").encode("ascii"))
