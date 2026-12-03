"""Position Controller application entry point."""

import sys

from src.core.config import APP_NAME
from src.core.logging import init_logging, logger
from src.core.services import Services
from src.core.tmp import clean_tmp_dir
from src.gui.app import run_gui

# --------------------------------------------------------------------------------------------------
# Application
# --------------------------------------------------------------------------------------------------
def main() -> int:
    """Prepare the process, then run the GUI on top of new core services."""
    init_logging()
    clean_tmp_dir()
    logger.info(f"Starting {APP_NAME}...")
    try:
        return run_gui(Services())
    finally:
        logger.info(f"Closing {APP_NAME}...")

# --------------------------------------------------------------------------------------------------
# Entrypoint
# --------------------------------------------------------------------------------------------------
if __name__ == "__main__":
    sys.exit(main())
