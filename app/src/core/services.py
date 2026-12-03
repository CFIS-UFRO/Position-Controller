"""Background services and their lifecycle."""

from src.core.gcode_controller import GCodeController
from src.core.serial_port_monitor import SerialPortMonitor

# --------------------------------------------------------------------------------------------------
# Services
# --------------------------------------------------------------------------------------------------
class Services:
    """Own and drive the application services.

    Call ``start`` once and ``shutdown`` before exiting.
    """

    def __init__(self) -> None:
        self.serial_port_monitor = SerialPortMonitor()
        self.gcode_controller = GCodeController(self.serial_port_monitor)

    def start(self) -> None:
        """Start background monitoring services."""
        self.serial_port_monitor.start_scanning()

    def shutdown(self) -> None:
        """Stop monitoring and close every serial connection."""
        self.serial_port_monitor.stop_scanning()
        self.serial_port_monitor.close_all_connections()
