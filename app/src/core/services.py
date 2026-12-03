"""Background services and their lifecycle."""

from src.core.config import APP_NAME
from src.core.gcode_controller import GCodeController
from src.core.logging import init_logging, logger
from src.core.paths import get_pyproject_file_path
from src.core.releases import get_pyproject_version
from src.core.serial_port_monitor import SerialPortMonitor
from src.core.tmp import clean_tmp_dir

# --------------------------------------------------------------------------------------------------
# Services
# --------------------------------------------------------------------------------------------------
class Services:
    """Own and drive the application services.

    Call ``start`` once and ``shutdown`` before exiting.
    """

    def __init__(self) -> None:
        self.version = get_pyproject_version(get_pyproject_file_path())
        self.serial_port_monitor = SerialPortMonitor()
        self.gcode_controller = GCodeController(self.serial_port_monitor)
        self._is_shut_down = False

    def start(self) -> None:
        """Start background monitoring services."""
        self.serial_port_monitor.start_scanning()

    def shutdown(self) -> None:
        """Stop monitoring and close every serial connection, once."""
        if self._is_shut_down:
            return
        self._is_shut_down = True
        self.serial_port_monitor.stop_scanning()
        self.serial_port_monitor.close_all_connections()
        logger.info(f"Closing {APP_NAME}...")

# --------------------------------------------------------------------------------------------------
# Initialization
# --------------------------------------------------------------------------------------------------
def init_core() -> Services:
    """Configure logging and temporary files, then build the application services."""
    init_logging()
    clean_tmp_dir()
    logger.info(f"Starting {APP_NAME}...")
    return Services()
