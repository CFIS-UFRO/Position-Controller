"""Position Controller application entry point."""

import sys

from src.core.config import APP_NAME
from src.core.gcode_controller import GCodeController
from src.core.logging import init_logging, logger
from src.core.serial_port_monitor import SerialPortMonitor
from src.core.tmp import clean_tmp_dir
from src.gui.app import run_gui

# --------------------------------------------------------------------------------------------------
# Application
# --------------------------------------------------------------------------------------------------
def main() -> int:
    """Prepare the process, start the core services, and run the GUI on top of them."""
    init_logging()
    clean_tmp_dir()
    logger.info(f"Starting {APP_NAME}...")
    serial_port_monitor = SerialPortMonitor()
    gcode_controller = GCodeController(serial_port_monitor)
    serial_port_monitor.start()
    try:
        return run_gui(serial_port_monitor, gcode_controller)
    finally:
        serial_port_monitor.stop()
        logger.info(f"Closing {APP_NAME}...")

# --------------------------------------------------------------------------------------------------
# Entrypoint
# --------------------------------------------------------------------------------------------------
if __name__ == "__main__":
    sys.exit(main())
